from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Iterable, List, Optional, Protocol

from financeiro.cartao import Cartao
from financeiro.categoria import Categoria
from financeiro.conta import ContaBancaria
from financeiro.forma_pagamento import Transferencia
from financeiro.lancamento import Despesa, Lancamento, Receita


class StatusConciliacao(Enum):
    CONCILIADO = "Conciliado"
    PENDENTE = "Pendente"


@dataclass(frozen=True)
class ItemExtrato:
    """Uma linha do extrato do banco, já interpretada pelo importador."""

    id_transacao: str
    data: date
    valor: float | Decimal
    descricao_bruta: str

    def __post_init__(self) -> None:
        # dataclass congelada: a conversão para Decimal precisa do object.__setattr__
        object.__setattr__(self, "valor", Decimal(str(self.valor)))
        if not self.id_transacao or not self.id_transacao.strip():
            raise ValueError("O identificador da transação bancária é obrigatório.")
        if self.valor == 0:
            raise ValueError("O valor da movimentação do extrato não pode ser zero.")


class MovimentoBancario(Protocol):
    """O que o conciliador precisa saber de um movimento do sistema.

    Lancamento e Fatura cumprem esse contrato sem herdar de nada em comum:
    basta terem estes atributos (duck typing).
    """

    valor: Decimal
    sinal: str
    data_movimento_bancario: Optional[date]
    descricao: str


@dataclass(frozen=True)
class ParConciliado:
    item: ItemExtrato
    movimento: MovimentoBancario

    @property
    def dias_de_diferenca(self) -> int:
        return abs((self.item.data - self.movimento.data_movimento_bancario).days)


@dataclass
class ResultadoConciliacao:
    """O que a conciliação encontrou, nos dois sentidos."""

    conciliados: List[ParConciliado] = field(default_factory=list)
    pendentes_no_extrato: List[ItemExtrato] = field(default_factory=list)
    pendentes_no_sistema: List[MovimentoBancario] = field(default_factory=list)

    @property
    def status(self) -> StatusConciliacao:
        if self.pendentes_no_extrato or self.pendentes_no_sistema:
            return StatusConciliacao.PENDENTE
        return StatusConciliacao.CONCILIADO

    @property
    def total_pendencias(self) -> int:
        return len(self.pendentes_no_extrato) + len(self.pendentes_no_sistema)


class ConciliadorBancario:
    """Confronta o extrato do banco com os movimentos registrados no sistema.

    Um item do extrato e um movimento do sistema formam um par quando têm o mesmo
    valor, o mesmo sentido (entrada ou saída) e datas que diferem no máximo
    `tolerancia_dias` (compensações de um dia para o outro são comuns).
    """

    def __init__(self, conta: ContaBancaria, tolerancia_dias: int = 0) -> None:
        if not isinstance(conta, ContaBancaria):
            raise TypeError("A conciliação bancária exige uma instância de ContaBancaria.")
        if tolerancia_dias < 0:
            raise ValueError("A tolerância de dias não pode ser negativa.")

        self.conta = conta
        self.tolerancia_dias = tolerancia_dias
        self._extrato: List[ItemExtrato] = []
        self._movimentos: List[MovimentoBancario] = []

    def carregar_extrato(self, itens: List[ItemExtrato]) -> None:
        ids_vistos = set()
        for item in itens:
            if item.id_transacao in ids_vistos:
                raise ValueError(f"Transação duplicada no extrato: {item.id_transacao}")
            ids_vistos.add(item.id_transacao)
        self._extrato = list(itens)

    def sincronizar_lancamentos(self, lancamentos: Iterable[Lancamento]) -> None:
        # Entra só o que passa pelo extrato desta conta: a compra no crédito e o
        # dinheiro vivo têm data_movimento_bancario None e ficam de fora.
        self._movimentos = [
            l for l in lancamentos
            if l.conta is self.conta and l.data_movimento_bancario is not None
        ]

    def sincronizar_faturas(self, cartoes: Iterable[Cartao]) -> None:
        """Faturas pagas por esta conta também são movimentos do extrato."""
        for cartao in cartoes:
            if cartao.conta_pagamento is self.conta:
                self._movimentos.extend(f for f in cartao.faturas if f.paga)

    def conciliar(self) -> ResultadoConciliacao:
        resultado = ResultadoConciliacao()
        disponiveis = list(self._movimentos)
        sem_par = list(self._extrato)

        # 1ª passada: só datas iguais. 2ª passada: dentro da tolerância.
        # Assim um par exato nunca é "roubado" por um par aproximado.
        for limite in sorted({0, self.tolerancia_dias}):
            ainda_sem_par = []
            for item in sem_par:
                par = self._melhor_par(item, disponiveis, limite)
                if par is None:
                    ainda_sem_par.append(item)
                else:
                    disponiveis.remove(par)
                    resultado.conciliados.append(ParConciliado(item, par))
            sem_par = ainda_sem_par

        resultado.pendentes_no_extrato = sem_par
        resultado.pendentes_no_sistema = disponiveis
        return resultado

    @staticmethod
    def _melhor_par(item: ItemExtrato, candidatos: List[MovimentoBancario],
                    limite_dias: int) -> Optional[MovimentoBancario]:
        sinal_item = "+" if item.valor > 0 else "-"
        compativeis = [
            m for m in candidatos
            if m.sinal == sinal_item
            and m.valor == abs(item.valor)
            and abs((item.data - m.data_movimento_bancario).days) <= limite_dias
        ]
        return min(compativeis, key=lambda m: abs((item.data - m.data_movimento_bancario).days),
                   default=None)

    def gerar_lancamento_sugerido(self, item: ItemExtrato, categoria_padrao: Categoria) -> Lancamento:
        """Registra no sistema um movimento que só existia no extrato.

        Atenção: criar o lançamento já altera o saldo da conta, como qualquer lançamento.
        """
        if item.valor > 0:
            return Receita(
                valor=item.valor,
                data=item.data,
                conta=self.conta,
                categoria=categoria_padrao,
                observacao=f"Conciliado automaticamente: {item.descricao_bruta}",
            )
        return Despesa(
            valor=abs(item.valor),
            data=item.data,
            conta=self.conta,
            forma_pagamento=Transferencia(),
            categoria=categoria_padrao,
            observacao=f"Conciliado automaticamente: {item.descricao_bruta}",
        )
