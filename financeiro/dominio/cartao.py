from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from financeiro.dominio.conta import ContaBancaria


class Fatura:
    """Agrupa as compras de um cartão numa competência (mês/ano).

    As compras no crédito não tiram dinheiro da conta. Quem tira é o
    pagamento da fatura, que debita o total de uma vez.
    """

    def __init__(self, cartao: "Cartao", mes: int, ano: int) -> None:
        self.cartao = cartao
        self.mes = mes
        self.ano = ano
        self._compras: List[Tuple[date, Decimal]] = []
        self.data_pagamento: Optional[date] = None

    def adicionar_compra(self, valor: float | Decimal, data: date) -> None:
        if self.paga:
            raise ValueError("Não é possível lançar compras numa fatura já paga.")
        self._compras.append((data, Decimal(str(valor))))

    @property
    def total(self) -> Decimal:
        return sum((v for _, v in self._compras), Decimal("0"))

    @property
    def paga(self) -> bool:
        return self.data_pagamento is not None

    def pagar(self, data: date) -> None:
        """Debita o total da fatura na conta vinculada ao cartão.

        Pagar a fatura NÃO gera uma nova Despesa: o gasto já foi registrado
        em cada compra. Registrar de novo contaria o mesmo gasto duas vezes.
        """
        if self.paga:
            raise ValueError("Esta fatura já foi paga.")
        if self.total <= 0:
            raise ValueError("Não há valor a pagar nesta fatura.")
        self.cartao.conta_pagamento.debitar(self.total)
        self.data_pagamento = data

    # Para a conciliação, a fatura paga é UM movimento de saída no extrato da conta.
    @property
    def valor(self) -> Decimal:
        return self.total

    @property
    def sinal(self) -> str:
        return "-"

    @property
    def data_movimento_bancario(self) -> Optional[date]:
        return self.data_pagamento

    @property
    def descricao(self) -> str:
        return f"Fatura {self.cartao.nome} {self.mes:02d}/{self.ano}"


class Cartao:
    """Cartão de crédito: tem limite, dia de fechamento e uma conta que paga a fatura."""

    def __init__(
        self,
        nome: str,
        limite: float | Decimal,
        dia_fechamento: int,
        conta_pagamento: ContaBancaria,
    ) -> None:
        if not nome or not nome.strip():
            raise ValueError("O nome do cartão não pode ser vazio.")
        limite = Decimal(str(limite))
        if limite <= 0:
            raise ValueError("O limite do cartão deve ser maior que zero.")
        if not (1 <= dia_fechamento <= 28):
            raise ValueError("O dia de fechamento deve estar entre 1 e 28.")
        if not isinstance(conta_pagamento, ContaBancaria):
            raise TypeError("A fatura do cartão precisa ser paga por uma ContaBancaria.")

        self.nome = nome.strip()
        self.limite: Decimal = limite
        self.dia_fechamento = dia_fechamento
        self.conta_pagamento = conta_pagamento
        self._faturas: Dict[Tuple[int, int], Fatura] = {}

    def competencia_da_compra(self, data: date) -> Tuple[int, int]:
        """Compra feita no dia do fechamento ou depois cai na fatura do mês seguinte."""
        if data.day < self.dia_fechamento:
            return data.month, data.year
        if data.month == 12:
            return 1, data.year + 1
        return data.month + 1, data.year

    def fatura(self, mes: int, ano: int) -> Fatura:
        chave = (ano, mes)
        if chave not in self._faturas:
            self._faturas[chave] = Fatura(self, mes, ano)
        return self._faturas[chave]

    @property
    def faturas(self) -> List[Fatura]:
        return [self._faturas[k] for k in sorted(self._faturas)]

    @property
    def limite_disponivel(self) -> Decimal:
        em_aberto = sum((f.total for f in self._faturas.values() if not f.paga), Decimal("0"))
        return self.limite - em_aberto

    def registrar_compra(self, valor: float | Decimal, data: date) -> Fatura:
        valor = Decimal(str(valor))
        if valor > self.limite_disponivel:
            raise ValueError(
                f"Limite insuficiente no cartão '{self.nome}'. "
                f"Disponível: {self.limite_disponivel:.2f}."
            )
        mes, ano = self.competencia_da_compra(data)
        fatura = self.fatura(mes, ano)
        fatura.adicionar_compra(valor, data)
        return fatura
