"""Manipuladores: as reações aos fatos do domínio.

Nenhum caso de uso conhece estas classes. Quem decide quem reage a qual evento é
a raiz de composição (financeiro/composicao.py), inscrevendo-as no barramento.
Cada manipulador é independente: um não sabe que o outro existe.
"""
import calendar
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable

from financeiro.aplicacao.portas import Notificador, RegistroAuditoria
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.lancamento import Despesa
from financeiro.dominio.orcamento import Orcamento
from financeiro.dominio.repositorios import RepositorioLancamento


def _reais(valor: Decimal) -> str:
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def descrever(evento: object) -> str:
    """Uma linha legível para cada fato; o nome do evento vem primeiro."""
    nome = type(evento).__name__
    if isinstance(evento, LancamentoRegistrado):
        return (f"{nome}: lançamento {evento.lancamento_id} ({evento.tipo}) de {_reais(evento.valor)} "
                f"em {evento.data:%d/%m/%Y}, conta {evento.conta_id}, categoria {evento.categoria}")
    if isinstance(evento, LancamentoReclassificado):
        return (f"{nome}: lançamento {evento.lancamento_id} passou de "
                f"{evento.categoria_anterior} para {evento.categoria_nova}")
    if isinstance(evento, ExtratoConciliado):
        return (f"{nome}: conta {evento.conta_id}, {evento.banco}, "
                f"{evento.inicio:%d/%m} a {evento.fim:%d/%m/%Y}: {evento.status} "
                f"({evento.conciliados} conciliados, {evento.pendentes_no_extrato} só no extrato, "
                f"{evento.pendentes_no_sistema} só no sistema)")
    return f"{nome}: {evento}"


class RegistrarAuditoria:
    """Reage a QUALQUER fato deixando uma linha na trilha de auditoria.

    É inscrito nos três tipos de evento: uma ideia só ("registre o que acontece")
    num lugar só, sem abrir nenhum caso de uso.
    """

    def __init__(self, registro: RegistroAuditoria) -> None:
        self._registro = registro

    def __call__(self, evento: object) -> None:
        self._registro.registrar(descrever(evento))


class AlertarOrcamentoEstourado:
    """Reage a lançamentos (novos ou reclassificados) avisando quando uma despesa estoura o orçamento.

    Busca de novo, no repositório, os gastos do mês da categoria: o evento traz só
    o lançamento que aconteceu, não a soma. Como o evento é publicado DEPOIS de o
    lançamento estar guardado, a soma já o inclui.
    """

    def __init__(self, orcamentos: Iterable[Orcamento], repositorio_lancamento: RepositorioLancamento,
                 notificador: Notificador) -> None:
        self._orcamentos: Dict[str, Orcamento] = {o.categoria: o for o in orcamentos}
        self._repositorio_lancamento = repositorio_lancamento
        self._notificador = notificador

    def __call__(self, evento: LancamentoRegistrado | LancamentoReclassificado) -> None:
        categoria = evento.categoria if isinstance(evento, LancamentoRegistrado) else evento.categoria_nova
        orcamento = self._orcamentos.get(categoria)
        if not evento.e_despesa or orcamento is None:
            return
        gasto = self._gasto_no_mes(categoria, evento.data)
        if orcamento.foi_estourado_por(evento.valor, gasto):
            self._notificador.notificar(orcamento.mensagem_de_estouro(gasto, evento.data.month, evento.data.year))

    def _gasto_no_mes(self, categoria: str, dia: date) -> Decimal:
        inicio = dia.replace(day=1)
        fim = dia.replace(day=calendar.monthrange(dia.year, dia.month)[1])
        return sum(
            (l.valor for l in self._repositorio_lancamento.listar_por_periodo(inicio, fim)
             if isinstance(l, Despesa) and l.categoria.nome == categoria),
            Decimal("0"),
        )
