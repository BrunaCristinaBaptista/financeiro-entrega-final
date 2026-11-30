"""Orçamento: quanto se pretende gastar, no máximo, numa categoria em um mês."""
from decimal import Decimal


def _reais(valor: Decimal) -> str:
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


class Orcamento:
    """Limite mensal de gastos de uma categoria.

    A regra "estourou ou não" mora aqui; quem soma os gastos do mês e quem avisa
    a pessoa são outras peças (o manipulador do evento e o notificador).
    """

    def __init__(self, categoria: str, limite_mensal: float | Decimal) -> None:
        if not categoria or not categoria.strip():
            raise ValueError("O orçamento precisa de uma categoria.")
        limite = Decimal(str(limite_mensal))
        if limite <= 0:
            raise ValueError("O limite mensal do orçamento deve ser maior que zero.")
        self.categoria = categoria.strip()
        self.limite_mensal = limite

    def estourado_com(self, gasto_no_mes: Decimal) -> bool:
        return gasto_no_mes > self.limite_mensal

    def foi_estourado_por(self, valor: Decimal, gasto_no_mes: Decimal) -> bool:
        """True só para o lançamento que CRUZOU o limite.

        `gasto_no_mes` já inclui `valor`. Sem esta regra, cada despesa depois do
        estouro geraria um alerta novo do mesmo estouro.
        """
        return self.estourado_com(gasto_no_mes) and not self.estourado_com(gasto_no_mes - valor)

    def mensagem_de_estouro(self, gasto_no_mes: Decimal, mes: int, ano: int) -> str:
        excesso = gasto_no_mes - self.limite_mensal
        return (
            f"Orçamento de {self.categoria} estourado em {mes:02d}/{ano}: "
            f"gasto {_reais(gasto_no_mes)} de {_reais(self.limite_mensal)} "
            f"({_reais(excesso)} acima)."
        )
