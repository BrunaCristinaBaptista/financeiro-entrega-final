from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP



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
        capital: float | Decimal,
        taxa: float | Decimal,
        periodos: float | Decimal,
    ) -> Decimal:
        capital, taxa, periodos = Decimal(str(capital)), Decimal(str(taxa)), Decimal(str(periodos))
        if capital < 0:
            raise ValueError("O capital não pode ser negativo.")
        if taxa < 0:
            raise ValueError("A taxa de juros não pode ser negativa.")
        if periodos < 0:
            raise ValueError("O número de períodos não pode ser negativo.")
        return self._montante_bruto(capital, taxa, periodos).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calcular_juros(
        self,
        capital: float | Decimal,
        taxa: float | Decimal,
        periodos: float | Decimal,
    ) -> Decimal:
        return self.calcular_montante(capital, taxa, periodos) - Decimal(str(capital))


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
