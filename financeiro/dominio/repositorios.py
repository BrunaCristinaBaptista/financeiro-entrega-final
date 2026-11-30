"""Contratos dos repositórios: o domínio diz o que precisa guardar e consultar.

Os contratos moram no domínio e falam a linguagem do negócio (conta, lançamento,
período), entregando objetos completos, nunca linhas ou dicionários. Como os dados
são guardados (dicionário em memória, SQLite, um ORM...) é problema da
infraestrutura, que implementa estes contratos.
"""
from abc import ABC, abstractmethod
from datetime import date
from typing import List

from financeiro.dominio.conta import Conta
from financeiro.dominio.forma_pagamento import CartaoDebito, Dinheiro, FormaPagamento, Pix, Transferencia
from financeiro.dominio.juros import JurosCompostos
from financeiro.dominio.lancamento import Despesa, Investimento, Lancamento
from financeiro.dominio.rendimento import (
    EstrategiaRendimento,
    RendimentoPoupanca,
    RendimentoPrefixado,
    SemRendimento,
)


class ContaNaoEncontradaError(Exception):
    pass


class LancamentoNaoEncontradoError(Exception):
    pass


class LancamentoNaoPersistivelError(ValueError):
    """O lançamento usa algo que esta etapa do sistema decidiu não guardar."""


class RepositorioConta(ABC):

    @abstractmethod
    def adicionar(self, conta: Conta) -> None:
        """Guarda uma conta nova e atribui a ela uma identidade."""

    @abstractmethod
    def obter(self, id: int) -> Conta:
        ...

    @abstractmethod
    def listar(self) -> List[Conta]:
        """Todas as contas, na ordem em que foram guardadas."""

    @abstractmethod
    def atualizar(self, conta: Conta) -> None:
        """Registra as mudanças (o saldo, principalmente) de uma conta já guardada."""


class RepositorioLancamento(ABC):

    @abstractmethod
    def adicionar(self, lancamento: Lancamento) -> None:
        """Guarda um lançamento novo e atribui a ele uma identidade.

        A conta do lançamento precisa ter sido guardada antes (o lançamento aponta
        para ela pelo id).
        """

    @abstractmethod
    def obter(self, id: int) -> Lancamento:
        ...

    @abstractmethod
    def listar(self) -> List[Lancamento]:
        """Todos os lançamentos, na ordem em que foram guardados."""

    @abstractmethod
    def atualizar(self, lancamento: Lancamento) -> None:
        """Registra as mudanças de um lançamento já guardado (categoria, rendimento...)."""

    @abstractmethod
    def listar_por_periodo(self, inicio: date, fim: date) -> List[Lancamento]:
        """Lançamentos com data entre `inicio` e `fim` (inclusive), em ordem de data.

        É o que o fechamento do mês precisa.
        """

    @abstractmethod
    def listar_da_conta(self, conta_id: int, inicio: date, fim: date) -> List[Lancamento]:
        """Lançamentos de uma conta num período, em ordem de data.

        É o que a conciliação precisa: o extrato é sempre de uma conta e de um período.
        """

    # ------------------------------------------------------------------
    # Regra comum às implementações: o que esta etapa sabe guardar.
    # Fica no contrato para que memória e SQLite recusem exatamente as
    # mesmas coisas (um repositório não pode aceitar o que o outro perderia).
    # ------------------------------------------------------------------
    FORMAS_PERSISTIVEIS = (Dinheiro, Pix, CartaoDebito, Transferencia)
    RENDIMENTOS_PERSISTIVEIS = (SemRendimento, RendimentoPoupanca, RendimentoPrefixado)

    def verificar_forma_pagamento(self, forma_pagamento: FormaPagamento) -> None:
        """Recusa, antes de criar a despesa, uma forma de pagamento que não seria guardada.

        Precisa ser verificável ANTES: criar uma despesa já debita a conta, e uma
        despesa recusada depois não pode ter mexido no saldo.
        """
        if type(forma_pagamento) not in self.FORMAS_PERSISTIVEIS:
            raise LancamentoNaoPersistivelError(
                f"Despesas com {forma_pagamento.descricao} ainda não são guardadas: "
                "cartões e faturas ficaram fora desta etapa."
            )

    def verificar_rendimento(self, estrategia: EstrategiaRendimento) -> None:
        """Recusa, antes de criar o investimento, um rendimento que não seria guardado."""
        if type(estrategia) not in self.RENDIMENTOS_PERSISTIVEIS or (
            isinstance(estrategia, RendimentoPrefixado) and not isinstance(estrategia.juros, JurosCompostos)
        ):
            raise LancamentoNaoPersistivelError(
                f"Investimentos com rendimento '{estrategia.descricao}' ainda não são guardados: "
                "só sem rendimento, poupança e pré-fixado com juros compostos."
            )

    def _garantir_persistivel(self, lancamento: Lancamento) -> None:
        if not isinstance(lancamento, Lancamento):
            raise TypeError("O repositório só guarda instâncias de Lancamento.")
        if lancamento.conta.id is None:
            raise ContaNaoEncontradaError(
                "A conta do lançamento precisa ser guardada antes do lançamento."
            )
        if isinstance(lancamento, Despesa):
            self.verificar_forma_pagamento(lancamento.forma_pagamento)
            if lancamento.estabelecimento is not None:
                raise LancamentoNaoPersistivelError(
                    "Despesas com estabelecimento ainda não são guardadas nesta etapa."
                )
        if isinstance(lancamento, Investimento):
            self.verificar_rendimento(lancamento.estrategia_rendimento)
