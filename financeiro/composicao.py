"""Raiz de composição: o ÚNICO lugar que conhece as três camadas e escolhe as peças concretas.

Fica fora das camadas porque precisa enxergar todas. Aqui se decide:
- onde os dados ficam (memória ou SQLite) e em que formato o relatório sai;
- quem reage a cada fato (as inscrições no barramento);
- o que acontece quando uma reação falha (isolar e registrar);
- quais regras classificam o extrato, e em que ordem (a corrente).
Trocar qualquer uma dessas decisões muda só este arquivo.
"""
import logging
import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable, List, Mapping, Optional

from financeiro.aplicacao.casos_de_uso import (
    AplicarInvestimento,
    CadastrarConta,
    ConciliarExtrato,
    GerarRelatorioMensal,
    ImportarExtrato,
    LancarPendenciasDoExtrato,
    ListarAuditoria,
    ListarContas,
    ListarLancamentosDoMes,
    ReclassificarLancamento,
    RegistrarDespesa,
    RegistrarReceita,
)
from financeiro.aplicacao.manipuladores import AlertarOrcamentoEstourado, RegistrarAuditoria
from financeiro.aplicacao.portas import BarramentoEventos, Manipulador, Notificador
from financeiro.dominio.classificacao import CategoriaProvisoria, PorHistorico, PorPalavraChave, montar_corrente
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.orcamento import Orcamento
from financeiro.infraestrutura.auditoria import RegistroAuditoriaMemoria, RegistroAuditoriaSQLite
from financeiro.infraestrutura.barramento_em_memoria import BarramentoEmMemoria
from financeiro.infraestrutura.exportacao import ExportadorCSV, ExportadorHTML, ExportadorMarkdown
from financeiro.infraestrutura.importadores import CriadorImportador
from financeiro.infraestrutura.leitores import CriadorLeitor
from financeiro.infraestrutura.notificacao import NotificadorTerminal
from financeiro.infraestrutura.repositorios_memoria import (
    RepositorioContaMemoria,
    RepositorioLancamentoMemoria,
    TransacaoMemoria,
)
from financeiro.infraestrutura.repositorios_sqlite import (
    RepositorioContaSQLite,
    RepositorioLancamentoSQLite,
    TransacaoSQLite,
    criar_esquema,
)

ARMAZENAMENTOS = ("memoria", "sqlite")
EXPORTADORES = {"html": ExportadorHTML, "md": ExportadorMarkdown, "csv": ExportadorCSV}

# Regras fixas da classificação do extrato. A ordem é a prioridade: a primeira
# palavra encontrada na descrição do banco decide.
PALAVRAS_CHAVE = {
    "farmácia": "Saúde",
    "drogaria": "Saúde",
    "tarifa": "Tarifas Bancárias",
    "fatura": "Cartão de Crédito",
    "uber": "Transporte",
    "ifood": "Alimentação",
    "mercado": "Alimentação",
}


@dataclass
class Aplicacao:
    """O sistema montado. Quem está de fora (a camada de entrada, os testes) só vê isto."""

    cadastrar_conta: CadastrarConta
    listar_contas: ListarContas
    registrar_receita: RegistrarReceita
    registrar_despesa: RegistrarDespesa
    aplicar_investimento: AplicarInvestimento
    reclassificar_lancamento: ReclassificarLancamento
    listar_lancamentos_do_mes: ListarLancamentosDoMes
    importar_extrato: ImportarExtrato
    conciliar_extrato: ConciliarExtrato
    lancar_pendencias_do_extrato: LancarPendenciasDoExtrato
    gerar_relatorio_mensal: GerarRelatorioMensal
    listar_auditoria: ListarAuditoria
    # À mão para testes e demonstrações: assinar uma reação nova sem abrir caso de uso.
    barramento: BarramentoEventos
    _ao_fechar: List[Callable[[], None]] = field(default_factory=list, repr=False)

    def fechar(self) -> None:
        """Libera os recursos abertos na montagem (a conexão com o banco, no SQLite)."""
        for liberar in self._ao_fechar:
            liberar()
        self._ao_fechar.clear()


def _armazenamento(armazenamento: str, caminho_banco: str):
    """Repositórios, transação e auditoria de uma configuração, compartilhando a mesma conexão."""
    if armazenamento == "memoria":
        return (RepositorioContaMemoria(), RepositorioLancamentoMemoria(), TransacaoMemoria(),
                RegistroAuditoriaMemoria(), [])
    if armazenamento == "sqlite":
        conexao = sqlite3.connect(caminho_banco)
        criar_esquema(conexao)
        transacao = TransacaoSQLite(conexao)  # UMA para todos: é o que permite agrupar gravações
        contas = RepositorioContaSQLite(conexao, transacao)
        lancamentos = RepositorioLancamentoSQLite(conexao, contas, transacao)
        return contas, lancamentos, transacao, RegistroAuditoriaSQLite(conexao, transacao), [conexao.close]
    raise ValueError(
        f"Armazenamento desconhecido: '{armazenamento}'. Use um destes: {', '.join(ARMAZENAMENTOS)}."
    )


def _nome_de(manipulador: Manipulador) -> str:
    return getattr(manipulador, "__name__", type(manipulador).__name__)


def montar_aplicacao(
    armazenamento: str = "sqlite",
    caminho_banco: str = ":memory:",
    formato_relatorio: str = "html",
    orcamentos: Optional[Mapping[str, Decimal]] = None,
    notificador: Optional[Notificador] = None,
    registrar_falha: Optional[Callable[[str], None]] = None,
    saida_alertas: Callable[[str], None] = print,
) -> Aplicacao:
    """Monta o sistema.

    `orcamentos` é {categoria: limite mensal}. `notificador` é por onde saem os
    alertas (padrão: o terminal, escrevendo em `saida_alertas`). `registrar_falha`
    recebe a mensagem de uma reação que falhou, além da auditoria (padrão: um
    warning no log do Python).
    """
    if formato_relatorio not in EXPORTADORES:
        raise ValueError(
            f"Formato de relatório desconhecido: '{formato_relatorio}'. Use um destes: {', '.join(EXPORTADORES)}."
        )
    contas, lancamentos, transacao, auditoria, ao_fechar = _armazenamento(armazenamento, caminho_banco)
    notificador = notificador or NotificadorTerminal(saida_alertas)
    registrar_falha = registrar_falha or logging.getLogger("financeiro").warning

    def isolar_falha(evento: object, manipulador: Manipulador, erro: Exception) -> None:
        # O fato já aconteceu (o lançamento está guardado): a falha de uma reação
        # não o desfaz. Fica registrada, na auditoria e no log, para alguém ver.
        mensagem = (f"FALHA: {_nome_de(manipulador)} não tratou {type(evento).__name__} "
                    f"({type(erro).__name__}: {erro})")
        auditoria.registrar(mensagem)
        registrar_falha(mensagem)

    barramento = BarramentoEmMemoria(ao_falhar=isolar_falha)

    # Quem reage a cada fato é decidido aqui. Os casos de uso só anunciam.
    registrar_auditoria = RegistrarAuditoria(auditoria)
    alertar = AlertarOrcamentoEstourado(
        [Orcamento(categoria, limite) for categoria, limite in (orcamentos or {}).items()],
        lancamentos, notificador)
    barramento.inscrever(LancamentoRegistrado, registrar_auditoria)
    barramento.inscrever(LancamentoRegistrado, alertar)
    barramento.inscrever(LancamentoReclassificado, registrar_auditoria)
    barramento.inscrever(LancamentoReclassificado, alertar)
    barramento.inscrever(ExtratoConciliado, registrar_auditoria)

    # A corrente de classificação: o que você já decidiu vale mais que a regra fixa.
    classificador = montar_corrente(PorHistorico(lancamentos), PorPalavraChave(PALAVRAS_CHAVE),
                                    CategoriaProvisoria())

    importar_extrato = ImportarExtrato(CriadorLeitor(), CriadorImportador())
    registro = (contas, lancamentos, transacao, barramento)
    return Aplicacao(
        cadastrar_conta=CadastrarConta(contas),
        listar_contas=ListarContas(contas),
        registrar_receita=RegistrarReceita(*registro),
        registrar_despesa=RegistrarDespesa(*registro),
        aplicar_investimento=AplicarInvestimento(*registro),
        reclassificar_lancamento=ReclassificarLancamento(lancamentos, barramento),
        listar_lancamentos_do_mes=ListarLancamentosDoMes(lancamentos),
        importar_extrato=importar_extrato,
        conciliar_extrato=ConciliarExtrato(importar_extrato, contas, lancamentos, barramento),
        lancar_pendencias_do_extrato=LancarPendenciasDoExtrato(contas, lancamentos, classificador,
                                                               transacao, barramento),
        gerar_relatorio_mensal=GerarRelatorioMensal(lancamentos, EXPORTADORES[formato_relatorio]()),
        listar_auditoria=ListarAuditoria(auditoria),
        barramento=barramento,
        _ao_fechar=ao_fechar,
    )
