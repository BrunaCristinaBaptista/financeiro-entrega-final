from decimal import Decimal, ROUND_HALF_UP
from typing import List
from financeiro.dominio.lancamento import (
    ContaRecorrente,
    Despesa,
    GastoFixo,
    Investimento,
    Lancamento,
    Receita,
)


class Fechamento:
    """Consolida as movimentações financeiras de um mês e ano específicos."""

    def __init__(self, mes: int, ano: int) -> None:
        if not (1 <= mes <= 12):
            raise ValueError("O mês do fechamento deve estar entre 1 e 12.")
        if ano < 2000:
            raise ValueError("O ano do fechamento deve ser igual ou superior a 2000.")

        self.mes = mes
        self.ano = ano
        self._lancamentos: List[Lancamento] = []

    @property
    def lancamentos(self) -> List[Lancamento]:
        """Cópia da lista: quem consulta não consegue alterar o fechamento por fora."""
        return list(self._lancamentos)

    def adicionar_lancamento(self, lancamento: Lancamento) -> None:
        if not isinstance(lancamento, Lancamento):
            raise TypeError("O item adicionado deve ser uma instância válida de Lancamento.")

        if lancamento.data.month != self.mes or lancamento.data.year != self.ano:
            periodo_lanc = f"{lancamento.data.month:02d}/{lancamento.data.year}"
            periodo_fech = f"{self.mes:02d}/{self.ano}"
            raise ValueError(
                f"Data incompatível: lançamento de {periodo_lanc} não pertence ao fechamento {periodo_fech}."
            )

        self._lancamentos.append(lancamento)

    @property
    def total_receitas(self) -> Decimal:
        return sum((l.valor for l in self._lancamentos if isinstance(l, Receita)), Decimal("0"))

    @property
    def total_despesas(self) -> Decimal:
        return sum((l.valor for l in self._lancamentos if isinstance(l, Despesa)), Decimal("0"))

    @property
    def total_investimentos_aportados(self) -> Decimal:
        return sum((l.valor for l in self._lancamentos if isinstance(l, Investimento)), Decimal("0"))

    @property
    def patrimonio_investido_total(self) -> Decimal:
        return sum((l.saldo_atualizado for l in self._lancamentos if isinstance(l, Investimento)), Decimal("0"))

    @property
    def rendimento_total_acumulado(self) -> Decimal:
        return self.patrimonio_investido_total - self.total_investimentos_aportados

    @property
    def resultado_liquido(self) -> Decimal:
        return self.total_receitas - self.total_despesas

    @property
    def taxa_poupanca_percentual(self) -> Decimal:
        if self.total_receitas <= 0:
            return Decimal("0")
        return (self.resultado_liquido / self.total_receitas * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def gastos_fixos(self) -> List[GastoFixo]:
        return [l for l in self._lancamentos if isinstance(l, GastoFixo)]

    @property
    def total_encargos_gastos_fixos(self) -> Decimal:
        return sum((g.diferenca_encargos for g in self.gastos_fixos), Decimal("0"))

    @property
    def contas_recorrentes(self) -> List[ContaRecorrente]:
        return [l for l in self._lancamentos if isinstance(l, ContaRecorrente)]

    @property
    def total_contas_atrasadas(self) -> int:
        return sum(1 for c in self.contas_recorrentes if c.pago_com_atraso)

    @property
    def investimentos(self) -> List[Investimento]:
        return [l for l in self._lancamentos if isinstance(l, Investimento)]

    def _formatar_moeda(self, valor: Decimal) -> str:
        sinal = "-" if valor < 0 else ""
        valor_abs = abs(valor)
        texto = f"{valor_abs:,.2f}"
        texto_br = texto.replace(",", "X").replace(".", ",").replace("X", ".")
        prefixo = f"{sinal} R$ " if sinal else "R$ "
        return f"{prefixo}{texto_br}"

    @property
    def total_receitas_formatado(self) -> str:
        return self._formatar_moeda(self.total_receitas)

    @property
    def total_despesas_formatado(self) -> str:
        return self._formatar_moeda(self.total_despesas)

    @property
    def resultado_liquido_formatado(self) -> str:
        return self._formatar_moeda(self.resultado_liquido)