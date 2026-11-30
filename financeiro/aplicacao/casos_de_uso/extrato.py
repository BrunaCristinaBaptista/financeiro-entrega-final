"""Casos de uso sobre o extrato bancário: importar, conciliar e lançar o que faltou."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List

from financeiro.aplicacao.portas import BarramentoEventos, FabricaImportador, FabricaLeitor, Transacao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.classificacao import Classificacao, RegraDeClassificacao
from financeiro.dominio.conciliador import ConciliadorBancario, ResultadoConciliacao
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoRegistrado
from financeiro.dominio.extrato import Banco, ItemExtrato
from financeiro.dominio.lancamento import Lancamento
from financeiro.dominio.repositorios import RepositorioConta, RepositorioLancamento


class ImportarExtrato:
    """Caso de uso: ler o arquivo de extrato de um banco e entender suas linhas.

    O leitor depende do formato do arquivo; o importador, do banco. As duas
    escolhas são feitas pelas fábricas injetadas, que a aplicação conhece só
    pelos contratos (portas).
    """

    def __init__(self, fabrica_leitor: FabricaLeitor, fabrica_importador: FabricaImportador) -> None:
        self._fabrica_leitor = fabrica_leitor
        self._fabrica_importador = fabrica_importador

    def executar(self, caminho: Path, banco: Banco) -> List[ItemExtrato]:
        registros = self._fabrica_leitor.criar_para(caminho).ler(caminho)
        return self._fabrica_importador.criar(banco).importar(registros)


class ConciliarExtrato:
    """Caso de uso: conferir o extrato de uma conta com os lançamentos guardados no período.

    Reaproveita ImportarExtrato em vez de receber as duas fábricas: conciliar
    pressupõe importar, e assim a forma de importar continua num lugar só.
    """

    def __init__(
        self,
        importar_extrato: ImportarExtrato,
        repositorio_conta: RepositorioConta,
        repositorio_lancamento: RepositorioLancamento,
        barramento: BarramentoEventos,
    ) -> None:
        self._importar_extrato = importar_extrato
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento
        self._barramento = barramento

    def executar(
        self,
        caminho_extrato: Path,
        banco: Banco,
        conta_id: int,
        inicio: date,
        fim: date,
        tolerancia_dias: int = 0,
    ) -> ResultadoConciliacao:
        conta = self._repositorio_conta.obter(conta_id)
        if not isinstance(conta, ContaBancaria):
            raise TypeError(f"A conta '{conta.nome}' não é bancária: não tem extrato para conciliar.")
        conciliador = ConciliadorBancario(conta, tolerancia_dias=tolerancia_dias)
        conciliador.carregar_extrato(self._importar_extrato.executar(caminho_extrato, banco))
        conciliador.sincronizar_lancamentos(self._repositorio_lancamento.listar_da_conta(conta_id, inicio, fim))
        resultado = conciliador.conciliar()
        self._barramento.publicar(ExtratoConciliado.de(conta_id, banco, inicio, fim, resultado))
        return resultado


@dataclass(frozen=True)
class PendenciaLancada:
    """Um movimento do extrato que virou lançamento, e qual regra escolheu a categoria."""

    lancamento: Lancamento
    classificacao: Classificacao


class LancarPendenciasDoExtrato:
    """Caso de uso: registrar no sistema os movimentos que só apareciam no extrato.

    A categoria de cada um é escolhida pela corrente de classificação (Chain of
    Responsibility), que chega pronta da raiz de composição: este caso de uso não
    sabe quais regras existem nem em que ordem. O que nenhuma regra souber
    classificar entra em "A Classificar", para a pessoa decidir.

    Todos os movimentos e o novo saldo são guardados numa transação só; os
    eventos saem depois, um por lançamento.
    """

    def __init__(
        self,
        repositorio_conta: RepositorioConta,
        repositorio_lancamento: RepositorioLancamento,
        classificador: RegraDeClassificacao,
        transacao: Transacao,
        barramento: BarramentoEventos,
    ) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento
        self._classificador = classificador
        self._transacao = transacao
        self._barramento = barramento

    def executar(self, conta_id: int, itens: List[ItemExtrato]) -> List[PendenciaLancada]:
        lancadas = []
        with self._transacao:
            conta = self._repositorio_conta.obter(conta_id)
            conciliador = ConciliadorBancario(conta)
            for item in itens:
                classificacao = self._classificador.classificar(item)
                lancamento = conciliador.gerar_lancamento_sugerido(item, Categoria.criar_ou_obter(classificacao.categoria))
                self._repositorio_lancamento.adicionar(lancamento)
                lancadas.append(PendenciaLancada(lancamento, classificacao))
            self._repositorio_conta.atualizar(conta)
        for pendencia in lancadas:
            self._barramento.publicar(LancamentoRegistrado.de(pendencia.lancamento))
        return lancadas
