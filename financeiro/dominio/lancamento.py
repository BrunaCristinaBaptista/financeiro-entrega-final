from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import Conta
from financeiro.dominio.estabelecimento import Estabelecimento
from financeiro.dominio.correcao_monetaria import CorrecaoMonetaria
from financeiro.dominio.forma_pagamento import FormaPagamento
from financeiro.dominio.juros import EstrategiaJuros
from financeiro.dominio.rendimento import EstrategiaRendimento, SemRendimento


def meses_completos(inicio: date, fim: date) -> int:
    """Quantos meses cheios se passaram entre duas datas (nunca negativo)."""
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    if fim.day < inicio.day:
        meses -= 1
    return max(meses, 0)


class Lancamento(ABC):
    """Classe base abstrata para qualquer movimentação financeira."""

    # Atributos que cada subclasse acrescenta aos da base; usados por reconstituir().
    CAMPOS_PROPRIOS: tuple = ()

    def __init__(
        self,
        valor: float | Decimal,
        data: date,
        conta: Conta,
        categoria: Categoria,
        observacao: Optional[str] = None,) -> None:
        valor = Decimal(str(valor))
        if valor <= 0:
            raise ValueError("O valor do lançamento deve ser maior que zero.")

        if not isinstance(data, date):
            raise ValueError("A data deve ser uma instância válida de date.")

        if not isinstance(conta, Conta):
            raise TypeError("O lançamento exige uma instância válida de Conta.")

        if not isinstance(categoria, Categoria):
            raise TypeError("O lançamento exige uma instância válida de Categoria.")

        self.valor: Decimal = valor
        self.data = data
        self.conta = conta
        self.categoria = categoria
        self.observacao = observacao.strip() if observacao and observacao.strip() else None
        self._id: Optional[int] = None

        self._processar_saldo()

    @classmethod
    def reconstituir(
        cls,
        id: int,
        valor: Decimal,
        data: date,
        conta: Conta,
        categoria: Categoria,
        observacao: Optional[str] = None,
        **campos_proprios,
    ) -> "Lancamento":
        """Reconstituir não é criar: o lançamento já existia e já mexeu no saldo da conta.

        Por isso não passa pelo __init__: lá, criar um lançamento credita ou debita a
        conta, e reler um lançamento guardado não pode movimentar dinheiro de novo.
        Quem chama é o repositório, ao reler um lançamento que ele mesmo guardou.
        """
        esperados = set(cls.CAMPOS_PROPRIOS)
        recebidos = set(campos_proprios)
        if esperados != recebidos:
            faltando = ", ".join(sorted(esperados - recebidos)) or "nenhum"
            sobrando = ", ".join(sorted(recebidos - esperados)) or "nenhum"
            raise TypeError(
                f"{cls.__name__}.reconstituir: faltam campos ({faltando}), sobram campos ({sobrando})."
            )
        lancamento = cls.__new__(cls)
        lancamento.valor = Decimal(str(valor))
        lancamento.data = data
        lancamento.conta = conta
        lancamento.categoria = categoria
        lancamento.observacao = observacao
        for nome, valor_campo in campos_proprios.items():
            setattr(lancamento, nome, valor_campo)
        lancamento._id = id
        return lancamento

    @property
    def id(self) -> Optional[int]:
        return self._id

    def atribuir_id(self, id: int) -> None:
        # A identidade é definida uma única vez, por quem guarda o objeto (o repositório).
        if self._id is not None:
            raise ValueError("O lançamento já possui identidade.")
        self._id = id

    def reclassificar(self, nova_categoria: Categoria) -> None:
        """Troca a categoria (ex.: um lançamento importado do extrato como "A Classificar")."""
        if not isinstance(nova_categoria, Categoria):
            raise TypeError("O lançamento exige uma instância válida de Categoria.")
        self.categoria = nova_categoria

    @abstractmethod
    def _processar_saldo(self) -> None:
        pass

    @property
    @abstractmethod
    def sinal(self) -> str:
        pass

    @property
    def data_movimento_bancario(self) -> Optional[date]:
        """Data em que o lançamento aparece no extrato do banco (None = não aparece)."""
        return self.data

    @property
    def descricao(self) -> str:
        return self.observacao or self.categoria.nome

    @property
    def valor_formatado(self) -> str:
        texto = f"{self.valor:,.2f}"
        texto_br = texto.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{self.sinal} R$ {texto_br}"


class Receita(Lancamento):
    """Representa entrada de recursos operacionais."""

    def __init__(
        self,
        valor: float | Decimal,
        data: date,
        conta: Conta,
        categoria: Categoria,
        observacao: Optional[str] = None,) -> None:
        super().__init__(
            valor=valor,
            data=data,
            conta=conta,
            categoria=categoria,
            observacao=observacao,
        )

    def _processar_saldo(self) -> None:
        self.conta.creditar(self.valor)

    @property
    def sinal(self) -> str:
        return "+"


class Despesa(Lancamento):
    """Representa saída de recursos operacionais."""

    CAMPOS_PROPRIOS = ("forma_pagamento", "estabelecimento")

    def __init__(
        self,
        valor: float | Decimal,
        data: date,
        conta: Conta,
        forma_pagamento: FormaPagamento,
        categoria: Optional[Categoria] = None,
        estabelecimento: Optional[Estabelecimento] = None,
        observacao: Optional[str] = None,) -> None:
        if not isinstance(forma_pagamento, FormaPagamento):
            raise TypeError("Despesa exige uma instância válida de FormaPagamento.")

        forma_pagamento.validar_conta(conta)

        categoria_final = categoria
        if categoria_final is None and estabelecimento is not None:
            categoria_final = estabelecimento.categoria_padrao

        if categoria_final is None:
            raise ValueError(
                "A despesa exige uma categoria ou um estabelecimento com categoria padrão."
            )

        self.forma_pagamento = forma_pagamento
        self.estabelecimento = estabelecimento

        super().__init__(
            valor=valor,
            data=data,
            conta=conta,
            categoria=categoria_final,
            observacao=observacao,
        )

    def _processar_saldo(self) -> None:
        # Strategy: a forma de pagamento decide o que acontece com o dinheiro
        # (débito imediato ou compra na fatura do cartão).
        self.forma_pagamento.processar(self.conta, self.valor, self.data)

    @property
    def data_movimento_bancario(self) -> Optional[date]:
        return self.forma_pagamento.data_movimento_bancario(self.data)

    @property
    def sinal(self) -> str:
        return "-"


class GastoFixo(Despesa):
    """Representa despesas parceladas ou financiamentos contratuais com valor esperado."""

    CAMPOS_PROPRIOS = Despesa.CAMPOS_PROPRIOS + ("valor_esperado", "numero_parcela", "total_parcelas")

    def __init__(
        self,
        valor_pago: float | Decimal,
        valor_esperado: float | Decimal,
        numero_parcela: int,
        total_parcelas: int,
        data: date,
        conta: Conta,
        forma_pagamento: FormaPagamento,
        categoria: Optional[Categoria] = None,
        estabelecimento: Optional[Estabelecimento] = None,
        observacao: Optional[str] = None,) -> None:
        valor_esperado = Decimal(str(valor_esperado))
        if valor_esperado <= 0:
            raise ValueError("O valor esperado deve ser maior que zero.")
        if numero_parcela <= 0 or total_parcelas <= 0:
            raise ValueError("As parcelas devem ser inteiros positivos.")
        if numero_parcela > total_parcelas:
            raise ValueError("O número da parcela não pode ser maior que o total de parcelas.")

        self.valor_esperado: Decimal = valor_esperado
        self.numero_parcela = numero_parcela
        self.total_parcelas = total_parcelas

        super().__init__(
            valor=valor_pago,
            data=data,
            conta=conta,
            forma_pagamento=forma_pagamento,
            categoria=categoria,
            estabelecimento=estabelecimento,
            observacao=observacao,
        )

    @property
    def diferenca_encargos(self) -> Decimal:
        """Variação monetária (positivo = encargos/juros, negativo = desconto)."""
        return self.valor - self.valor_esperado

    @property
    def indicador_parcela(self) -> str:
        return f"{self.numero_parcela:02d}/{self.total_parcelas:02d}"


class ContaRecorrente(Despesa):
    """Representa contas de consumo mensal contínuo cujo valor varia a cada fatura."""

    CAMPOS_PROPRIOS = Despesa.CAMPOS_PROPRIOS + ("data_vencimento", "mes_competencia", "ano_competencia")

    def __init__(
        self,
        valor_pago: float | Decimal,
        data_vencimento: date,
        mes_competencia: int,
        ano_competencia: int,
        data_pagamento: date,
        conta: Conta,
        forma_pagamento: FormaPagamento,
        categoria: Optional[Categoria] = None,
        estabelecimento: Optional[Estabelecimento] = None,
        observacao: Optional[str] = None,) -> None:
        if not (1 <= mes_competencia <= 12):
            raise ValueError("Mês de competência inválido (deve ser entre 1 e 12).")
        if not isinstance(data_vencimento, date):
            raise ValueError("Data de vencimento inválida.")

        self.data_vencimento = data_vencimento
        self.mes_competencia = mes_competencia
        self.ano_competencia = ano_competencia

        super().__init__(
            valor=valor_pago,
            data=data_pagamento,
            conta=conta,
            forma_pagamento=forma_pagamento,
            categoria=categoria,
            estabelecimento=estabelecimento,
            observacao=observacao,
        )

    @property
    def pago_com_atraso(self) -> bool:
        return self.data > self.data_vencimento

    @property
    def dias_atraso(self) -> int:
        return max((self.data - self.data_vencimento).days, 0)

    def calcular_juros_atraso(
        self,
        estrategia: EstrategiaJuros,
        taxa_mensal: float | Decimal = Decimal("0.01"),
    ) -> Decimal:
        """Quanto de juros o atraso custou sobre o valor da conta.

        A estratégia vem por parâmetro: a regra de juros depende do contrato
        de cada conta, não é uma característica fixa da ContaRecorrente.
        Mês comercial de 30 dias.
        """
        if not self.pago_com_atraso:
            return Decimal("0")
        meses = Decimal(self.dias_atraso) / Decimal(30)
        return estrategia.calcular_juros(self.valor, taxa_mensal, meses)

    @property
    def competencia_formatada(self) -> str:
        return f"{self.mes_competencia:02d}/{self.ano_competencia}"


class Investimento(Lancamento):
    """Representa aplicação de capital em títulos/fundos com acompanhamento de rendimento."""

    CAMPOS_PROPRIOS = ("produto", "estrategia_rendimento", "data_vencimento", "saldo_atualizado")

    def __init__(
        self,
        valor_aplicado: float | Decimal,
        data_aplicacao: date,
        conta: Conta,
        categoria: Categoria,
        produto: str,
        estrategia_rendimento: Optional[EstrategiaRendimento] = None,
        data_vencimento: Optional[date] = None,
        observacao: Optional[str] = None,) -> None:
        if not produto or not produto.strip():
            raise ValueError("O nome do produto de investimento é obrigatório.")
        if data_vencimento is not None and data_vencimento <= data_aplicacao:
            raise ValueError("O vencimento deve ser posterior à data de aplicação.")

        self.produto = produto.strip()
        # A regra de rendimento é combinada na aplicação e vale até o vencimento:
        # por isso fica guardada como atributo (como o Cupom dentro do Pedido).
        self.estrategia_rendimento: EstrategiaRendimento = (
            estrategia_rendimento if estrategia_rendimento is not None else SemRendimento()
        )
        self.data_vencimento = data_vencimento
        self.saldo_atualizado: Decimal = Decimal(str(valor_aplicado))

        super().__init__(
            valor=valor_aplicado,
            data=data_aplicacao,
            conta=conta,
            categoria=categoria,
            observacao=observacao,
        )

    def _processar_saldo(self) -> None:
        self.conta.debitar(self.valor)

    @property
    def indexador(self) -> str:
        return self.estrategia_rendimento.descricao

    def atualizar_rendimento(self, novo_saldo: float | Decimal) -> None:
        """Ajuste manual, ex.: copiar o saldo que o banco informou."""
        novo_saldo = Decimal(str(novo_saldo))
        if novo_saldo < 0:
            raise ValueError("O saldo atualizado não pode ser negativo.")
        self.saldo_atualizado = novo_saldo

    def meses_rendendo(self, ate: date) -> int:
        """Meses de rendimento até a data, sem passar do vencimento."""
        if ate < self.data:
            raise ValueError("A data de consulta é anterior à aplicação.")
        limite = min(ate, self.data_vencimento) if self.data_vencimento else ate
        return meses_completos(self.data, limite)

    def saldo_em(self, data: date) -> Decimal:
        return self.estrategia_rendimento.calcular_saldo(self.valor, self.meses_rendendo(data))

    def atualizar_rendimento_ate(self, data: date) -> None:
        """Calcula o saldo pela estratégia de rendimento e atualiza o investimento."""
        self.saldo_atualizado = self.saldo_em(data)

    def ganho_real(self, correcao: CorrecaoMonetaria, ate: date) -> Decimal:
        """Rendimento descontada a inflação: o quanto o dinheiro cresceu de verdade.

        A correção vem por parâmetro: o usuário escolhe contra qual índice comparar.
        """
        meses = self.meses_rendendo(ate)
        return self.saldo_em(ate) - correcao.corrigir(self.valor, meses)

    @property
    def rendimento_total(self) -> Decimal:
        return self.saldo_atualizado - self.valor

    @property
    def rentabilidade_percentual(self) -> Decimal:
        return (self.rendimento_total / self.valor * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def sinal(self) -> str:
        return "-"