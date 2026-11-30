"""Casos de uso que registram ou alteram lançamentos.

Os três primeiros repetem o ciclo "obter a conta → criar o lançamento → guardar o
lançamento → guardar a conta". Criar o lançamento já altera o saldo da conta (regra
do domínio), por isso a conta também precisa ser atualizada.

Duas regras valem para todos (entrega final):
- as duas gravações acontecem numa TRANSAÇÃO só: ou ficam as duas, ou nenhuma.
  Sem isso, uma falha entre elas deixaria um lançamento guardado com o saldo antigo;
- o evento é publicado DEPOIS da transação confirmada. Um evento descreve um fato,
  e o fato só existe depois de guardado. As reações não fazem parte do registro.
"""
import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Callable, List, Optional, TypeVar

from financeiro.aplicacao.portas import BarramentoEventos, Transacao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import Conta
from financeiro.dominio.eventos import LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.forma_pagamento import FormaPagamento
from financeiro.dominio.lancamento import Despesa, Investimento, Lancamento, Receita
from financeiro.dominio.rendimento import EstrategiaRendimento
from financeiro.dominio.repositorios import RepositorioConta, RepositorioLancamento

L = TypeVar("L", bound=Lancamento)


class _RegistrarLancamento:
    """O ciclo comum aos três casos de uso de registro (não é usado de fora)."""

    def __init__(
        self,
        repositorio_conta: RepositorioConta,
        repositorio_lancamento: RepositorioLancamento,
        transacao: Transacao,
        barramento: BarramentoEventos,
    ) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento
        self._transacao = transacao
        self._barramento = barramento

    def _registrar(self, conta_id: int, criar: Callable[[Conta], L]) -> L:
        with self._transacao:
            conta = self._repositorio_conta.obter(conta_id)
            lancamento = criar(conta)
            self._repositorio_lancamento.adicionar(lancamento)
            self._repositorio_conta.atualizar(conta)
        self._barramento.publicar(LancamentoRegistrado.de(lancamento))
        return lancamento


class RegistrarReceita(_RegistrarLancamento):
    """Caso de uso: registrar uma entrada de dinheiro numa conta."""

    def executar(self, conta_id: int, valor: Decimal, data: date, categoria: str,
                 observacao: Optional[str] = None) -> Receita:
        return self._registrar(conta_id, lambda conta: Receita(
            valor, data, conta, Categoria.criar_ou_obter(categoria), observacao=observacao))


class RegistrarDespesa(_RegistrarLancamento):
    """Caso de uso: registrar um gasto, informando como ele foi pago."""

    def executar(self, conta_id: int, valor: Decimal, data: date, forma_pagamento: FormaPagamento,
                 categoria: str, observacao: Optional[str] = None) -> Despesa:
        # Pergunta antes de criar: criar a despesa já debita a conta, e uma despesa
        # que o repositório recusaria não pode ter mexido no saldo.
        self._repositorio_lancamento.verificar_forma_pagamento(forma_pagamento)
        return self._registrar(conta_id, lambda conta: Despesa(
            valor, data, conta, forma_pagamento, Categoria.criar_ou_obter(categoria), observacao=observacao))


class AplicarInvestimento(_RegistrarLancamento):
    """Caso de uso: tirar dinheiro de uma conta e aplicar num investimento."""

    def executar(self, conta_id: int, valor: Decimal, data: date, produto: str,
                 estrategia_rendimento: Optional[EstrategiaRendimento] = None,
                 data_vencimento: Optional[date] = None, categoria: str = "Investimentos") -> Investimento:
        if estrategia_rendimento is not None:
            self._repositorio_lancamento.verificar_rendimento(estrategia_rendimento)
        return self._registrar(conta_id, lambda conta: Investimento(
            valor, data, conta, Categoria.criar_ou_obter(categoria), produto,
            estrategia_rendimento=estrategia_rendimento, data_vencimento=data_vencimento))


class ReclassificarLancamento:
    """Caso de uso: corrigir a categoria de um lançamento (ex.: os importados como "A Classificar")."""

    def __init__(self, repositorio_lancamento: RepositorioLancamento, barramento: BarramentoEventos) -> None:
        self._repositorio_lancamento = repositorio_lancamento
        self._barramento = barramento

    def executar(self, lancamento_id: int, categoria: str) -> Lancamento:
        lancamento = self._repositorio_lancamento.obter(lancamento_id)
        anterior = lancamento.categoria.nome
        lancamento.reclassificar(Categoria.criar_ou_obter(categoria))
        if lancamento.categoria.nome == anterior:
            return lancamento  # nada mudou: não há fato para anunciar
        self._repositorio_lancamento.atualizar(lancamento)
        self._barramento.publicar(LancamentoReclassificado.de(lancamento, anterior))
        return lancamento


@dataclass(frozen=True)
class ResumoDoMes:
    """O que a consulta do mês devolve: os lançamentos, na ordem das datas."""

    mes: int
    ano: int
    lancamentos: List[Lancamento]


class ListarLancamentosDoMes:
    """Caso de uso de consulta: o que entrou e saiu num mês."""

    def __init__(self, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, mes: int, ano: int) -> ResumoDoMes:
        if not 1 <= mes <= 12:
            raise ValueError("O mês deve estar entre 1 e 12.")
        fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
        return ResumoDoMes(mes, ano, self._repositorio_lancamento.listar_por_periodo(date(ano, mes, 1), fim))
