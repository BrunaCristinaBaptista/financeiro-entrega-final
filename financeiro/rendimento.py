from abc import ABC, abstractmethod
from decimal import Decimal
from typing import List

from financeiro.juros import EstrategiaJuros, JurosCompostos
from financeiro.moeda import Numero, arredondar, dinheiro, para_decimal


class EstrategiaRendimento(ABC):
    """Contrato: dado um valor aplicado e quantos meses se passaram, quanto vale a aplicação."""

    @property
    @abstractmethod
    def descricao(self) -> str:
        pass

    @abstractmethod
    def calcular_saldo(self, valor_aplicado: Numero, meses: int) -> Decimal:
        pass

    def calcular_rendimento(self, valor_aplicado: Numero, meses: int) -> Decimal:
        return self.calcular_saldo(valor_aplicado, meses) - dinheiro(valor_aplicado)

    @staticmethod
    def _validar(valor_aplicado: Decimal, meses: int) -> None:
        if valor_aplicado <= 0:
            raise ValueError("O valor aplicado deve ser maior que zero.")
        if meses < 0:
            raise ValueError("O número de meses não pode ser negativo.")


class SemRendimento(EstrategiaRendimento):
    """Dinheiro parado (ex.: reserva na conta sem remuneração). Equivale ao SemDesconto do e-commerce."""

    @property
    def descricao(self) -> str:
        return "Sem rendimento"

    def calcular_saldo(self, valor_aplicado: Numero, meses: int) -> Decimal:
        valor = para_decimal(valor_aplicado)
        self._validar(valor, meses)
        return arredondar(valor)


class RendimentoTaxaFixa(EstrategiaRendimento):
    """Base para rendimentos com taxa mensal fixa.

    Não refaz a conta de juros: reaproveita uma EstrategiaJuros por composição,
    do mesmo jeito que o Cupom reaproveita a EstrategiaDesconto.
    """

    def __init__(self, taxa_mensal: Numero, juros: EstrategiaJuros | None = None) -> None:
        taxa = para_decimal(taxa_mensal)
        if taxa <= 0:
            raise ValueError("A taxa mensal deve ser maior que zero.")
        self.taxa_mensal = taxa
        self._juros = juros if juros is not None else JurosCompostos()

    def calcular_saldo(self, valor_aplicado: Numero, meses: int) -> Decimal:
        valor = para_decimal(valor_aplicado)
        self._validar(valor, meses)
        return self._juros.calcular_montante(valor, self.taxa_mensal, meses)


class RendimentoPoupanca(RendimentoTaxaFixa):
    """Poupança simplificada: taxa mensal fixa (padrão 0,5% a.m.), capitalizada todo mês.

    Simplificação consciente: a regra real usa TR e muda conforme a Selic.
    """

    def __init__(self, taxa_mensal: Numero = Decimal("0.005")) -> None:
        super().__init__(taxa_mensal)

    @property
    def descricao(self) -> str:
        return f"Poupança ({self.taxa_mensal * 100:.2f}% a.m.)"


class RendimentoPrefixado(RendimentoTaxaFixa):
    """CDB/LCI pré-fixado: a taxa é combinada no dia da aplicação e não muda."""

    @property
    def descricao(self) -> str:
        return f"Pré-fixado ({self.taxa_mensal * 100:.2f}% a.m.)"


class RendimentoPosfixado(EstrategiaRendimento):
    """CDB pós-fixado: rende um percentual de um índice (ex.: 110% do CDI) que muda todo mês.

    Não cabe em EstrategiaJuros, porque não existe uma taxa fixa: cada mês tem a sua.
    """

    def __init__(
        self,
        percentual_do_indice: Numero,
        taxas_mensais_indice: List[Numero],
        nome_indice: str = "CDI",
    ) -> None:
        percentual = para_decimal(percentual_do_indice)
        if percentual <= 0:
            raise ValueError("O percentual do índice deve ser maior que zero.")
        self.percentual_do_indice = percentual
        self.taxas_mensais_indice = [para_decimal(t) for t in taxas_mensais_indice]
        self.nome_indice = nome_indice

    @property
    def descricao(self) -> str:
        return f"{self.percentual_do_indice * 100:.0f}% {self.nome_indice}"

    def calcular_saldo(self, valor_aplicado: Numero, meses: int) -> Decimal:
        valor = para_decimal(valor_aplicado)
        self._validar(valor, meses)
        if meses > len(self.taxas_mensais_indice):
            raise ValueError(
                f"Faltam taxas do {self.nome_indice}: pedidos {meses} meses, "
                f"informados {len(self.taxas_mensais_indice)}."
            )
        saldo = valor
        for taxa_indice in self.taxas_mensais_indice[:meses]:
            saldo *= 1 + taxa_indice * self.percentual_do_indice
        return arredondar(saldo)
