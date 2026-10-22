from abc import ABC, abstractmethod
from decimal import Decimal

from financeiro.moeda import Numero, arredondar, dinheiro, para_decimal


class EstrategiaJuros(ABC):
    """Contrato para qualquer forma de calcular juros sobre um capital.

    Entradas sempre iguais (capital, taxa por período, número de períodos);
    o que muda entre as implementações é só a fórmula.
    """

    @property
    @abstractmethod
    def descricao(self) -> str:
        pass

    @abstractmethod
    def _montante_bruto(self, capital: Decimal, taxa: Decimal, periodos: Decimal) -> Decimal:
        pass

    def calcular_montante(
        self,
        capital: Numero,
        taxa: Numero,
        periodos: Numero,
    ) -> Decimal:
        capital, taxa, periodos = para_decimal(capital), para_decimal(taxa), para_decimal(periodos)
        if capital < 0:
            raise ValueError("O capital não pode ser negativo.")
        if taxa < 0:
            raise ValueError("A taxa de juros não pode ser negativa.")
        if periodos < 0:
            raise ValueError("O número de períodos não pode ser negativo.")
        return arredondar(self._montante_bruto(capital, taxa, periodos))

    def calcular_juros(
        self,
        capital: Numero,
        taxa: Numero,
        periodos: Numero,
    ) -> Decimal:
        return self.calcular_montante(capital, taxa, periodos) - dinheiro(capital)


class JurosSimples(EstrategiaJuros):
    """M = C * (1 + i * n): os juros incidem sempre sobre o capital inicial."""

    @property
    def descricao(self) -> str:
        return "Juros simples"

    def _montante_bruto(self, capital: Decimal, taxa: Decimal, periodos: Decimal) -> Decimal:
        return capital * (1 + taxa * periodos)


class JurosCompostos(EstrategiaJuros):
    """M = C * (1 + i) ^ n: juros sobre juros."""

    @property
    def descricao(self) -> str:
        return "Juros compostos"

    def _montante_bruto(self, capital: Decimal, taxa: Decimal, periodos: Decimal) -> Decimal:
        return capital * (1 + taxa) ** periodos
