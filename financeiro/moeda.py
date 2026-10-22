"""Tudo o que o sistema faz com dinheiro passa por aqui.

Valores monetários são sempre Decimal com 2 casas. Quem chama pode passar
int, float, str ou Decimal: a conversão é feita por str() para não herdar o
erro de representação do float (Decimal(0.1) != Decimal("0.1")).
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Union

Numero = Union[int, float, str, Decimal]

CENTAVO = Decimal("0.01")
ZERO = Decimal("0.00")


def para_decimal(valor: Numero) -> Decimal:
    """Converte sem arredondar (usado para taxas, que têm mais de 2 casas)."""
    if isinstance(valor, bool):
        raise TypeError("Valor booleano não é um número válido.")
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, (int, float, str)):
        return Decimal(str(valor))
    raise TypeError(f"Valor numérico inválido: {valor!r}")


def arredondar(valor: Decimal) -> Decimal:
    """Arredonda para centavos (arredondamento comercial: 0,005 sobe)."""
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def dinheiro(valor: Numero) -> Decimal:
    """Converte e arredonda para centavos: é o formato de todo valor em reais."""
    return arredondar(para_decimal(valor))


def formatar_brl(valor: Numero) -> str:
    """R$ 1.234,56 (e "- R$ 1.234,56" para negativos)."""
    v = dinheiro(valor)
    texto = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"- R$ {texto}" if v < 0 else f"R$ {texto}"


def formatar_percentual(valor: Numero) -> str:
    """12,50%"""
    return f"{dinheiro(valor):.2f}".replace(".", ",") + "%"
