from decimal import Decimal
from typing import Any, Dict, List, Optional
from financeiro.conciliador import ConciliadorBancario, ItemExtrato
from financeiro.fechamento import Fechamento
from financeiro.lancamento import Despesa
from financeiro.moeda import ZERO, arredondar, formatar_brl, formatar_percentual


class RelatorioExtrato:
    """Consolida os dados de Fechamento e Conciliação em relatórios analíticos e dados gráficos."""

    def __init__(
        self,
        fechamento: Fechamento,
        conciliador: Optional[ConciliadorBancario] = None,) -> None:
        if not isinstance(fechamento, Fechamento):
            raise TypeError("O relatório exige uma instância válida de Fechamento.")

        self.fechamento = fechamento
        self.conciliador = conciliador

    def gastos_por_categoria(self) -> Dict[str, Dict[str, Decimal]]:
        totais: Dict[str, Decimal] = {}
        for l in self.fechamento._lancamentos:
            if isinstance(l, Despesa):
                nome_cat = l.categoria.nome
                totais[nome_cat] = totais.get(nome_cat, ZERO) + l.valor

        total_geral = self.fechamento.total_despesas
        resultado = {}
        for cat, valor in totais.items():
            pct = arredondar(valor / total_geral * 100) if total_geral > 0 else ZERO
            resultado[cat] = {
                "valor_total": valor,
                "percentual": pct,
            }
        return resultado

    def movimentacoes_nao_contabilizadas(self) -> List[ItemExtrato]:
        if not self.conciliador:
            return []
        resultado_conciliacao = self.conciliador.conciliar()
        return resultado_conciliacao["pendentes"]

    @property
    def total_saidas_nao_contabilizadas(self) -> Decimal:
        itens = self.movimentacoes_nao_contabilizadas()
        return abs(sum((i.valor for i in itens if i.valor < 0), ZERO))

    @property
    def total_entradas_nao_contabilizadas(self) -> Decimal:
        itens = self.movimentacoes_nao_contabilizadas()
        return sum((i.valor for i in itens if i.valor > 0), ZERO)

    def dados_graficos(self) -> Dict[str, Any]:
        gastos_cat = self.gastos_por_categoria()
        total_fixo = sum((g.valor for g in self.fechamento.gastos_fixos), ZERO)
        total_recorrente = sum((c.valor for c in self.fechamento.contas_recorrentes), ZERO)
        total_variavel = self.fechamento.total_despesas - (total_fixo + total_recorrente)

        return {
            "comparativo_mensal": {
                "labels": ["Receitas", "Despesas", "Aportes Invest."],
                "valores": [
                    self.fechamento.total_receitas,
                    self.fechamento.total_despesas,
                    self.fechamento.total_investimentos_aportados,
                ],
            },
            "perfil_despesas": {
                "labels": ["Gastos Fixos", "Contas Recorrentes", "Gastos Variáveis"],
                "valores": [total_fixo, total_recorrente, max(ZERO, total_variavel)],
            },
            "despesas_por_categoria": {
                "labels": list(gastos_cat.keys()),
                "valores": [dados["valor_total"] for dados in gastos_cat.values()],
                "percentuais": [dados["percentual"] for dados in gastos_cat.values()],
            },
            "carteira_investimentos": {
                "labels": [inv.produto for inv in self.fechamento.investimentos],
                "aportado": [inv.valor for inv in self.fechamento.investimentos],
                "saldo_atual": [inv.saldo_atualizado for inv in self.fechamento.investimentos],
            },
            "status_conciliacao": {
                "labels": ["Lançados no Sistema", "Pendentes no Extrato"],
                "valores": [
                    len(self.fechamento._lancamentos),
                    len(self.movimentacoes_nao_contabilizadas()),
                ],
            },
        }

    def gerar_extrato_texto(self) -> str:
        linhas = [
            "==================================================",
            f"          EXTRATO CONSOLIDADO: {self.fechamento.mes:02d}/{self.fechamento.ano}",
            "==================================================",
            f"Receitas Totais:       {self.fechamento.total_receitas_formatado}",
            f"Despesas Totais:       {self.fechamento.total_despesas_formatado}",
            f"Resultado Líquido:     {self.fechamento.resultado_liquido_formatado}",
            f"Taxa de Poupança:      {formatar_percentual(self.fechamento.taxa_poupanca_percentual)}",
            "--------------------------------------------------",
            "GASTOS CONTRATUAIS / FIXOS:",
        ]

        if not self.fechamento.gastos_fixos:
            linhas.append("  (Nenhum gasto fixo/parcelado registrado)")
        else:
            for gf in self.fechamento.gastos_fixos:
                encargo_str = f" [Variação: {formatar_brl(gf.diferenca_encargos)}]" if gf.diferenca_encargos != 0 else ""
                linhas.append(
                    f"  • {gf.categoria.nome} (Parc. {gf.indicador_parcela}): "
                    f"{formatar_brl(gf.valor)}{encargo_str}"
                )

        linhas.append("--------------------------------------------------")
        linhas.append("CONTAS RECORRENTES (CONSUMO):")
        if not self.fechamento.contas_recorrentes:
            linhas.append("  (Nenhuma conta recorrente registrada)")
        else:
            for cr in self.fechamento.contas_recorrentes:
                status_atraso = " [PAGO COM ATRASO]" if cr.pago_com_atraso else " [EM DIA]"
                linhas.append(
                    f"  • {cr.categoria.nome} (Comp. {cr.competencia_formatada}): "
                    f"{formatar_brl(cr.valor)}{status_atraso}"
                )

        linhas.append("--------------------------------------------------")
        linhas.append("POSIÇÃO DE INVESTIMENTOS:")
        if not self.fechamento.investimentos:
            linhas.append("  (Nenhum aporte no mês)")
        else:
            for inv in self.fechamento.investimentos:
                linhas.append(
                    f"  • {inv.produto} ({inv.indexador}): "
                    f"Aporte: {formatar_brl(inv.valor)} | "
                    f"Saldo Atual: {formatar_brl(inv.saldo_atualizado)} | "
                    f"Rendimento: {formatar_brl(inv.rendimento_total)} ({formatar_percentual(inv.rentabilidade_percentual)})"
                )
            linhas.append(
                f"  Total Aportado: {formatar_brl(self.fechamento.total_investimentos_aportados)} | "
                f"Patrimônio Atual: {formatar_brl(self.fechamento.patrimonio_investido_total)}"
            )

        linhas.append("--------------------------------------------------")
        linhas.append("AUDITORIA BANCÁRIA (NÃO CONTABILIZADOS):")
        pendentes = self.movimentacoes_nao_contabilizadas()
        if not pendentes:
            linhas.append("  [OK] Todas as movimentações bancárias estão registradas.")
        else:
            linhas.append(f"  [ALERTA] {len(pendentes)} movimentações pendentes no extrato:")
            for p in pendentes:
                sinal = "+" if p.valor > 0 else "-"
                v_fmt = formatar_brl(abs(p.valor))
                linhas.append(f"    - {p.data.strftime('%d/%m')} | {p.descricao_bruta:<20} | {sinal} {v_fmt}")

        linhas.append("==================================================")
        return "\n".join(linhas)