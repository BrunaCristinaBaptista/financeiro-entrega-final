"""O extrato bancário visto pelo domínio: de qual banco veio e o que cada linha diz.

Como o arquivo é lido e em que formato cada banco escreve são detalhes de
infraestrutura (leitores e importadores). O domínio só conhece o resultado.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class Banco(Enum):
    NUBANK = "Nubank"
    BANCO_DO_BRASIL = "Banco do Brasil"


@dataclass(frozen=True)
class ItemExtrato:
    """Uma linha do extrato do banco, já interpretada pelo importador."""

    id_transacao: str
    data: date
    valor: float | Decimal
    descricao_bruta: str

    def __post_init__(self) -> None:
        # dataclass congelada: a conversão para Decimal precisa do object.__setattr__
        object.__setattr__(self, "valor", Decimal(str(self.valor)))
        if not self.id_transacao or not self.id_transacao.strip():
            raise ValueError("O identificador da transação bancária é obrigatório.")
        if self.valor == 0:
            raise ValueError("O valor da movimentação do extrato não pode ser zero.")
