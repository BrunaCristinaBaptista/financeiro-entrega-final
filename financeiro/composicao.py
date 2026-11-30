"""Raiz de composição: o ÚNICO lugar que conhece as três camadas e escolhe as peças concretas.

Fica fora das camadas porque precisa enxergar todas. Escolher onde os dados ficam
(memória ou SQLite) e em que formato o relatório sai é uma decisão de montagem,
não de domínio: trocar uma peça muda só este arquivo.
"""
import sqlite3
from dataclasses import dataclass, field
from typing import Callable, List

from financeiro.aplicacao.casos_de_uso import (
    AplicarInvestimento,
    CadastrarConta,
    ConciliarExtrato,
    GerarRelatorioMensal,
    ImportarExtrato,
    LancarPendenciasDoExtrato,
    ListarContas,
    ReclassificarLancamento,
    RegistrarDespesa,
    RegistrarReceita,
)
from financeiro.dominio.repositorios import RepositorioConta, RepositorioLancamento
from financeiro.infraestrutura.exportacao import ExportadorCSV, ExportadorHTML, ExportadorMarkdown
from financeiro.infraestrutura.importadores import CriadorImportador
from financeiro.infraestrutura.leitores import CriadorLeitor
from financeiro.infraestrutura.repositorios_memoria import RepositorioContaMemoria, RepositorioLancamentoMemoria
from financeiro.infraestrutura.repositorios_sqlite import (
    RepositorioContaSQLite,
    RepositorioLancamentoSQLite,
    criar_esquema,
)

ARMAZENAMENTOS = ("memoria", "sqlite")
EXPORTADORES = {"html": ExportadorHTML, "md": ExportadorMarkdown, "csv": ExportadorCSV}


@dataclass
class Aplicacao:
    """Os casos de uso prontos para usar. Quem está de fora (main.py, testes) só vê isto."""

    cadastrar_conta: CadastrarConta
    listar_contas: ListarContas
    registrar_receita: RegistrarReceita
    registrar_despesa: RegistrarDespesa
    aplicar_investimento: AplicarInvestimento
    reclassificar_lancamento: ReclassificarLancamento
    importar_extrato: ImportarExtrato
    conciliar_extrato: ConciliarExtrato
    lancar_pendencias_do_extrato: LancarPendenciasDoExtrato
    gerar_relatorio_mensal: GerarRelatorioMensal
    _ao_fechar: List[Callable[[], None]] = field(default_factory=list, repr=False)

    def fechar(self) -> None:
        """Libera os recursos abertos na montagem (a conexão com o banco, no SQLite)."""
        for liberar in self._ao_fechar:
            liberar()
        self._ao_fechar.clear()


def _repositorios(armazenamento: str, caminho_banco: str):
    if armazenamento == "memoria":
        return RepositorioContaMemoria(), RepositorioLancamentoMemoria(), []
    if armazenamento == "sqlite":
        conexao = sqlite3.connect(caminho_banco)
        criar_esquema(conexao)
        contas = RepositorioContaSQLite(conexao)
        return contas, RepositorioLancamentoSQLite(conexao, contas), [conexao.close]
    raise ValueError(
        f"Armazenamento desconhecido: '{armazenamento}'. Use um destes: {', '.join(ARMAZENAMENTOS)}."
    )


def montar_aplicacao(
    armazenamento: str = "sqlite",
    caminho_banco: str = ":memory:",
    formato_relatorio: str = "html",
) -> Aplicacao:
    if formato_relatorio not in EXPORTADORES:
        raise ValueError(
            f"Formato de relatório desconhecido: '{formato_relatorio}'. Use um destes: {', '.join(EXPORTADORES)}."
        )
    contas: RepositorioConta
    lancamentos: RepositorioLancamento
    contas, lancamentos, ao_fechar = _repositorios(armazenamento, caminho_banco)

    importar_extrato = ImportarExtrato(CriadorLeitor(), CriadorImportador())
    return Aplicacao(
        cadastrar_conta=CadastrarConta(contas),
        listar_contas=ListarContas(contas),
        registrar_receita=RegistrarReceita(contas, lancamentos),
        registrar_despesa=RegistrarDespesa(contas, lancamentos),
        aplicar_investimento=AplicarInvestimento(contas, lancamentos),
        reclassificar_lancamento=ReclassificarLancamento(lancamentos),
        importar_extrato=importar_extrato,
        conciliar_extrato=ConciliarExtrato(importar_extrato, contas, lancamentos),
        lancar_pendencias_do_extrato=LancarPendenciasDoExtrato(contas, lancamentos),
        gerar_relatorio_mensal=GerarRelatorioMensal(lancamentos, EXPORTADORES[formato_relatorio]()),
        _ao_fechar=ao_fechar,
    )
