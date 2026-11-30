"""Caso de uso: gerar e gravar o relatório de um mês."""
import calendar
from datetime import date
from pathlib import Path
from typing import Optional

from financeiro.aplicacao.portas import Exportador
from financeiro.aplicacao.relatorio import RelatorioExtrato
from financeiro.dominio.conciliador import ResultadoConciliacao
from financeiro.dominio.fechamento import Fechamento
from financeiro.dominio.repositorios import RepositorioLancamento


class GerarRelatorioMensal:
    """Monta o fechamento do mês com os lançamentos guardados e entrega ao exportador."""

    def __init__(self, repositorio_lancamento: RepositorioLancamento, exportador: Exportador) -> None:
        self._repositorio_lancamento = repositorio_lancamento
        self._exportador = exportador

    def executar(
        self,
        mes: int,
        ano: int,
        pasta_saida: Path,
        conciliacao: Optional[ResultadoConciliacao] = None,
    ) -> Path:
        fechamento = Fechamento(mes=mes, ano=ano)
        ultimo_dia = calendar.monthrange(ano, mes)[1]
        for lancamento in self._repositorio_lancamento.listar_por_periodo(date(ano, mes, 1), date(ano, mes, ultimo_dia)):
            fechamento.adicionar_lancamento(lancamento)
        relatorio = RelatorioExtrato(fechamento, conciliacao)
        return self._exportador.exportar(relatorio, pasta_saida, f"relatorio_{ano}_{mes:02d}")
