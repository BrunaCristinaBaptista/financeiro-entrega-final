from decimal import Decimal
from abc import ABC, abstractmethod
from datetime import date
from typing import Optional
from financeiro.dominio.cartao import Cartao, Fatura
from financeiro.dominio.conta import CarteiraFisica, Conta, ContaBancaria


class FormaPagamento(ABC):
    """Estratégia de pagamento: decide de onde o dinheiro sai.

    Cada forma responde a duas perguntas:
      - validar_conta: de qual tipo de conta ela pode sair;
      - processar: o que acontece com o dinheiro no momento da despesa.

    A Despesa não conhece nenhuma forma concreta: ela só chama processar().
    """

    @property
    @abstractmethod
    def descricao(self) -> str:
        pass

    @abstractmethod
    def validar_conta(self, conta: Conta) -> None:
        pass

    def processar(self, conta: Conta, valor: float | Decimal, data: date) -> None:
        """Comportamento padrão (à vista): o valor sai do saldo na hora."""
        conta.debitar(valor)

    def data_movimento_bancario(self, data_lancamento: date) -> Optional[date]:
        """Padrão: a saída aparece no extrato do banco no mesmo dia do lançamento."""
        return data_lancamento

    def __eq__(self, outro: object) -> bool:
        # Vale para formas sem estado (Pix, Dinheiro...). O cartão de crédito sobrescreve.
        if not isinstance(outro, FormaPagamento):
            return False
        return self.__class__ is outro.__class__

    def __hash__(self) -> int:
        return hash(self.__class__)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}()"


class Dinheiro(FormaPagamento):
    @property
    def descricao(self) -> str:
        return "Dinheiro"

    def validar_conta(self, conta: Conta) -> None:
        if not isinstance(conta, CarteiraFisica):
            raise ValueError(
                f"Pagamentos em dinheiro vivo exigem uma Carteira Física como origem, "
                f"mas foi informada a conta '{conta.nome}'."
            )

    def data_movimento_bancario(self, data_lancamento: date) -> Optional[date]:
        return None  # dinheiro vivo nunca aparece em extrato bancário


class Pix(FormaPagamento):
    @property
    def descricao(self) -> str:
        return "Pix"

    def validar_conta(self, conta: Conta) -> None:
        if not conta.permite_pagamento_eletronico:
            raise ValueError(
                f"A conta '{conta.nome}' não suporta transações via Pix por não ser eletrônica."
            )


class CartaoDebito(FormaPagamento):
    @property
    def descricao(self) -> str:
        return "Cartão de Débito"

    def validar_conta(self, conta: Conta) -> None:
        if not isinstance(conta, ContaBancaria):
            raise ValueError(
                f"Cartão de Débito exige vínculo com Conta Bancária, "
                f"mas foi informada a conta '{conta.nome}'."
            )


class Transferencia(FormaPagamento):
    @property
    def descricao(self) -> str:
        return "Transferência"

    def validar_conta(self, conta: Conta) -> None:
        if not conta.permite_pagamento_eletronico:
            raise ValueError(
                f"A conta '{conta.nome}' não permite transferências eletrônicas bancárias."
            )


class CartaoCredito(FormaPagamento):
    """Compra no crédito: não mexe no saldo, consome o limite e entra na fatura do cartão."""

    def __init__(self, cartao: Cartao) -> None:
        if not isinstance(cartao, Cartao):
            raise TypeError("CartaoCredito exige uma instância de Cartao.")
        self.cartao = cartao
        self.fatura: Optional[Fatura] = None

    @property
    def descricao(self) -> str:
        return f"Cartão de Crédito ({self.cartao.nome})"

    def validar_conta(self, conta: Conta) -> None:
        if not conta.e_a_mesma_conta_que(self.cartao.conta_pagamento):
            raise ValueError(
                f"A compra no cartão '{self.cartao.nome}' deve ser lançada na conta "
                f"'{self.cartao.conta_pagamento.nome}', que paga a fatura."
            )

    def processar(self, conta: Conta, valor: float | Decimal, data: date) -> None:
        self.fatura = self.cartao.registrar_compra(valor, data)

    def data_movimento_bancario(self, data_lancamento: date) -> Optional[date]:
        # A compra no crédito não aparece no extrato da conta: quem aparece é a fatura paga.
        return None

    def __eq__(self, outro: object) -> bool:
        return isinstance(outro, CartaoCredito) and outro.cartao is self.cartao

    def __hash__(self) -> int:
        return id(self.cartao)

    def __repr__(self) -> str:
        return f"CartaoCredito({self.cartao.nome!r})"
