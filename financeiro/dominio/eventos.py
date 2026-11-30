"""Eventos de domínio: fatos que já aconteceram e que interessam a outras partes do sistema.

Cada evento tem nome no passado e é imutável (dataclass congelada). Os eventos
carregam IDENTIFICADORES e VALORES, não os objetos do domínio:

- um Lancamento é mutável (pode ser reclassificado depois); um evento que o
  carregasse mudaria junto, e um fato não pode mudar;
- conta e lançamento são persistidos, então quem precisar do objeto inteiro pode
  buscá-lo no repositório pelo id;
- valores simples (Decimal, date, str) permitiriam, no futuro, mandar o evento
  para outro processo (uma fila) sem levar o grafo de objetos junto.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from financeiro.dominio.conciliador import ResultadoConciliacao
from financeiro.dominio.extrato import Banco
from financeiro.dominio.lancamento import Despesa, Lancamento


def _id_obrigatorio(lancamento: Lancamento) -> int:
    if lancamento.id is None:
        raise ValueError("Só um lançamento já guardado (com id) pode virar um evento.")
    return lancamento.id


@dataclass(frozen=True)
class LancamentoRegistrado:
    """Fato: um lançamento foi guardado e o saldo da conta já foi alterado."""

    lancamento_id: int
    conta_id: int
    tipo: str            # "Receita", "Despesa", "ContaRecorrente", ...
    e_despesa: bool      # Despesa e subclasses: é o que conta para um orçamento
    valor: Decimal
    data: date
    categoria: str
    descricao: str

    @classmethod
    def de(cls, lancamento: Lancamento) -> "LancamentoRegistrado":
        return cls(
            lancamento_id=_id_obrigatorio(lancamento),
            conta_id=lancamento.conta.id,
            tipo=type(lancamento).__name__,
            e_despesa=isinstance(lancamento, Despesa),
            valor=lancamento.valor,
            data=lancamento.data,
            categoria=lancamento.categoria.nome,
            descricao=lancamento.descricao,
        )


@dataclass(frozen=True)
class LancamentoReclassificado:
    """Fato: um lançamento guardado mudou de categoria."""

    lancamento_id: int
    e_despesa: bool
    valor: Decimal
    data: date
    categoria_anterior: str
    categoria_nova: str

    @classmethod
    def de(cls, lancamento: Lancamento, categoria_anterior: str) -> "LancamentoReclassificado":
        return cls(
            lancamento_id=_id_obrigatorio(lancamento),
            e_despesa=isinstance(lancamento, Despesa),
            valor=lancamento.valor,
            data=lancamento.data,
            categoria_anterior=categoria_anterior,
            categoria_nova=lancamento.categoria.nome,
        )


@dataclass(frozen=True)
class ExtratoConciliado:
    """Fato: o extrato de uma conta foi conferido com os lançamentos de um período."""

    conta_id: int
    banco: str
    inicio: date
    fim: date
    status: str
    conciliados: int
    pendentes_no_extrato: int
    pendentes_no_sistema: int

    @classmethod
    def de(cls, conta_id: int, banco: Banco, inicio: date, fim: date,
           resultado: ResultadoConciliacao) -> "ExtratoConciliado":
        return cls(
            conta_id=conta_id,
            banco=banco.value,
            inicio=inicio,
            fim=fim,
            status=resultado.status.value,
            conciliados=len(resultado.conciliados),
            pendentes_no_extrato=len(resultado.pendentes_no_extrato),
            pendentes_no_sistema=len(resultado.pendentes_no_sistema),
        )
