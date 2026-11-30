from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP
from typing import List



class CorrecaoMonetaria(ABC):
    """Contrato: corrigir um valor pela variação de um índice ao longo de N meses.

    Diferente de juros, aqui não existe UMA taxa: cada mês tem a sua variação,
    informada pelo usuário (ex.: os IPCAs mensais divulgados pelo IBGE).
    """

    def __init__(self, nome_indice: str, variacoes_mensais: List[float | Decimal]) -> None:
        if not nome_indice or not nome_indice.strip():
            raise ValueError("O nome do índice é obrigatório.")
        if not variacoes_mensais:
            raise ValueError("Informe pelo menos uma variação mensal do índice.")
        self.nome_indice = nome_indice.strip()
        self.variacoes_mensais = [Decimal(str(v)) for v in variacoes_mensais]

    @property
    def descricao(self) -> str:
        return f"Correção pelo {self.nome_indice}"

    @abstractmethod
    def _fator(self, variacoes: List[Decimal]) -> Decimal:
        pass

    def corrigir(self, valor: float | Decimal, meses: int) -> Decimal:
        valor = Decimal(str(valor))
        if valor < 0:
            raise ValueError("O valor a corrigir não pode ser negativo.")
        if meses < 0:
            raise ValueError("O número de meses não pode ser negativo.")
        if meses > len(self.variacoes_mensais):
            raise ValueError(
                f"Faltam variações do {self.nome_indice}: pedidos {meses} meses, "
                f"informados {len(self.variacoes_mensais)}."
            )
        if meses == 0:
            return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return (valor * self._fator(self.variacoes_mensais[:meses])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def percentual_acumulado(self, meses: int) -> Decimal:
        """Variação total no período, em %, para exibir no relatório."""
        return (self.corrigir(Decimal("100"), meses) - 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class CorrecaoIndiceAcumulado(CorrecaoMonetaria):
    """Índices de inflação (IPCA, INPC, IGP-M): as variações mensais se acumulam sobre si.

    fator = (1 + v1) * (1 + v2) * ... * (1 + vn)

    IPCA e INPC NÃO são classes separadas: o cálculo é idêntico, só muda a série de números.
    São duas instâncias desta mesma classe.
    """

    def _fator(self, variacoes: List[Decimal]) -> Decimal:
        fator = Decimal("1")
        for v in variacoes:
            fator *= 1 + v
        return fator


class CorrecaoSelic(CorrecaoMonetaria):
    """Selic no modelo da Receita Federal para restituições:
    soma das taxas mensais + 1% no mês em que o valor é disponibilizado.

    fator = 1 + (s1 + s2 + ... + s(n-1)) + 0,01
    """

    ACRESCIMO_MES_FINAL = Decimal("0.01")

    def __init__(self, variacoes_mensais: List[float | Decimal]) -> None:
        super().__init__("Selic", variacoes_mensais)

    def _fator(self, variacoes: List[Decimal]) -> Decimal:
        return 1 + sum(variacoes[:-1], Decimal("0")) + self.ACRESCIMO_MES_FINAL
