"""Casos de uso sobre o extrato bancário: importar, conciliar e lançar o que faltou."""
from datetime import date
from pathlib import Path
from typing import List

from financeiro.aplicacao.portas import FabricaImportador, FabricaLeitor
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import ConciliadorBancario, ResultadoConciliacao
from financeiro.dominio.conta import ContaBancaria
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
    ) -> None:
        self._importar_extrato = importar_extrato
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento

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
        return conciliador.conciliar()


class LancarPendenciasDoExtrato:
    """Caso de uso: registrar no sistema os movimentos que só apareciam no extrato.

    Entram numa categoria provisória ("A Classificar"), para depois serem
    corrigidos com ReclassificarLancamento.
    """

    CATEGORIA_PROVISORIA = "A Classificar"

    def __init__(self, repositorio_conta: RepositorioConta, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, conta_id: int, itens: List[ItemExtrato]) -> List[Lancamento]:
        conta = self._repositorio_conta.obter(conta_id)
        conciliador = ConciliadorBancario(conta)
        categoria = Categoria.criar_ou_obter(self.CATEGORIA_PROVISORIA)
        lancados = []
        for item in itens:
            lancamento = conciliador.gerar_lancamento_sugerido(item, categoria)
            self._repositorio_lancamento.adicionar(lancamento)
            lancados.append(lancamento)
        self._repositorio_conta.atualizar(conta)
        return lancados
