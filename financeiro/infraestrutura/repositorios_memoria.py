"""Repositórios em memória: a primeira implementação dos contratos.

Servem para resolver o desenho antes da tecnologia e para testes rápidos. Os dados
somem quando o programa termina.
"""
from datetime import date
from typing import Dict, List

from financeiro.aplicacao.portas import Transacao
from financeiro.dominio.conta import Conta
from financeiro.dominio.lancamento import Lancamento
from financeiro.dominio.repositorios import (
    ContaNaoEncontradaError,
    LancamentoNaoEncontradoError,
    RepositorioConta,
    RepositorioLancamento,
)


class RepositorioContaMemoria(RepositorioConta):

    def __init__(self) -> None:
        self._contas: Dict[int, Conta] = {}
        self._proximo_id = 1

    def adicionar(self, conta: Conta) -> None:
        conta.atribuir_id(self._proximo_id)
        self._contas[self._proximo_id] = conta
        self._proximo_id += 1

    def obter(self, id: int) -> Conta:
        if id not in self._contas:
            raise ContaNaoEncontradaError(f"Conta {id} não encontrada.")
        return self._contas[id]

    def listar(self) -> List[Conta]:
        return list(self._contas.values())

    def atualizar(self, conta: Conta) -> None:
        # Em memória o objeto já é o mesmo que está no dicionário; o método
        # existe porque faz parte do contrato (no SQLite, esquecê-lo perde dados).
        if conta.id is None or conta.id not in self._contas:
            raise ContaNaoEncontradaError("A conta nunca foi adicionada.")
        self._contas[conta.id] = conta


class RepositorioLancamentoMemoria(RepositorioLancamento):

    def __init__(self) -> None:
        self._lancamentos: Dict[int, Lancamento] = {}
        self._proximo_id = 1

    def adicionar(self, lancamento: Lancamento) -> None:
        self._garantir_persistivel(lancamento)
        lancamento.atribuir_id(self._proximo_id)
        self._lancamentos[self._proximo_id] = lancamento
        self._proximo_id += 1

    def obter(self, id: int) -> Lancamento:
        if id not in self._lancamentos:
            raise LancamentoNaoEncontradoError(f"Lançamento {id} não encontrado.")
        return self._lancamentos[id]

    def listar(self) -> List[Lancamento]:
        return list(self._lancamentos.values())

    def atualizar(self, lancamento: Lancamento) -> None:
        if lancamento.id is None or lancamento.id not in self._lancamentos:
            raise LancamentoNaoEncontradoError("O lançamento nunca foi adicionado.")
        self._garantir_persistivel(lancamento)
        self._lancamentos[lancamento.id] = lancamento

    def listar_por_periodo(self, inicio: date, fim: date) -> List[Lancamento]:
        return self._ordenados(l for l in self._lancamentos.values() if inicio <= l.data <= fim)

    def listar_da_conta(self, conta_id: int, inicio: date, fim: date) -> List[Lancamento]:
        return self._ordenados(
            l for l in self._lancamentos.values()
            if l.conta.id == conta_id and inicio <= l.data <= fim
        )

    @staticmethod
    def _ordenados(lancamentos) -> List[Lancamento]:
        return sorted(lancamentos, key=lambda l: (l.data, l.id))


class TransacaoMemoria(Transacao):
    """Transação que não desfaz nada: em memória não há o que confirmar.

    Limite consciente: se algo falhar no meio de um caso de uso, o que já foi
    alterado nos objetos continua alterado. O SQLite é quem garante o tudo-ou-nada;
    a versão em memória existe para testes rápidos e demonstrações.
    """

    def __enter__(self) -> "TransacaoMemoria":
        return self

    def __exit__(self, tipo, erro, rastro) -> None:
        return None
