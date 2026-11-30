from datetime import date
from decimal import Decimal
import pytest
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.correcao_monetaria import CorrecaoIndiceAcumulado, CorrecaoSelic
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.juros import JurosCompostos, JurosSimples
from financeiro.dominio.lancamento import ContaRecorrente, Investimento
from financeiro.dominio.rendimento import (
    EstrategiaRendimento,
    RendimentoPoupanca,
    RendimentoPosfixado,
    RendimentoPrefixado,
    SemRendimento,
)


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def conta():
    return ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=10000.0)


@pytest.fixture
def cat():
    return Categoria.criar_ou_obter("Investimentos")


# ---------------- Juros ----------------

def test_juros_simples_incidem_sempre_sobre_o_capital():
    assert JurosSimples().calcular_montante(1000, Decimal("0.01"), 12) == Decimal("1120.00")
    assert JurosSimples().calcular_juros(1000, Decimal("0.01"), 12) == Decimal("120.00")


def test_juros_compostos_rendem_juros_sobre_juros():
    assert JurosCompostos().calcular_montante(1000, Decimal("0.01"), 12) == Decimal("1126.83")


def test_mesmas_entradas_resultados_diferentes_conforme_a_estrategia():
    simples = JurosSimples().calcular_montante(1000, Decimal("0.02"), 24)
    compostos = JurosCompostos().calcular_montante(1000, Decimal("0.02"), 24)
    assert compostos > simples


def test_zero_periodos_devolve_o_proprio_capital():
    assert JurosCompostos().calcular_montante(500, Decimal("0.05"), 0) == Decimal("500.00")


@pytest.mark.parametrize("capital, taxa, periodos", [(-1, 0.01, 1), (100, -0.01, 1), (100, 0.01, -1)])
def test_juros_rejeitam_entradas_negativas(capital, taxa, periodos):
    with pytest.raises(ValueError):
        JurosSimples().calcular_montante(capital, taxa, periodos)


# ---------------- Rendimento ----------------

def test_poupanca_usa_taxa_padrao_de_meio_por_cento():
    assert RendimentoPoupanca().calcular_saldo(1000, 12) == Decimal("1061.68")


def test_prefixado_reaproveita_juros_compostos():
    assert RendimentoPrefixado(Decimal("0.01")).calcular_saldo(1000, 12) == Decimal("1126.83")


def test_prefixado_aceita_outra_estrategia_de_juros_por_composicao():
    rendimento = RendimentoPrefixado(Decimal("0.01"), juros=JurosSimples())
    assert rendimento.calcular_saldo(1000, 12) == Decimal("1120.00")


def test_posfixado_rende_percentual_do_indice_mes_a_mes():
    cdb = RendimentoPosfixado(Decimal("1.10"), [Decimal("0.01"), Decimal("0.01")])
    assert cdb.descricao == "110% CDI"
    assert cdb.calcular_saldo(1000, 2) == Decimal("1022.12")


def test_posfixado_sem_taxas_suficientes_lanca_erro():
    cdb = RendimentoPosfixado(Decimal("1.00"), [Decimal("0.01")])
    with pytest.raises(ValueError, match="Faltam taxas"):
        cdb.calcular_saldo(1000, 2)


def test_sem_rendimento_mantem_o_valor():
    assert SemRendimento().calcular_saldo(1000, 24) == Decimal("1000.00")


def test_taxa_zero_ou_negativa_e_rejeitada():
    with pytest.raises(ValueError):
        RendimentoPrefixado(0)


# ---------------- Investimento guardando a estratégia ----------------

def test_investimento_calcula_saldo_pela_estrategia_guardada(conta, cat):
    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "CDB Pré",
                       estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")))
    assert inv.saldo_em(date(2027, 1, 10)) == Decimal("1126.83")
    assert inv.saldo_em(date(2027, 1, 9)) == Decimal("1115.67")  # 11 meses completos


def test_investimento_para_de_render_no_vencimento(conta, cat):
    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "CDB 6 meses",
                       estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")),
                       data_vencimento=date(2026, 7, 10))
    assert inv.meses_rendendo(date(2027, 1, 10)) == 6
    assert inv.saldo_em(date(2027, 1, 10)) == Decimal("1061.52")


def test_vencimento_antes_da_aplicacao_e_rejeitado(conta, cat):
    with pytest.raises(ValueError, match="vencimento"):
        Investimento(1000.0, date(2026, 1, 10), conta, cat, "CDB",
                     data_vencimento=date(2026, 1, 1))


def test_atualizar_rendimento_ate_alimenta_o_fechamento(conta, cat):
    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "CDB Pré",
                       estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")))
    inv.atualizar_rendimento_ate(date(2027, 1, 10))
    assert inv.saldo_atualizado == Decimal("1126.83")
    assert inv.rendimento_total == Decimal("126.83")


def test_investimento_sem_estrategia_nao_rende(conta, cat):
    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "Reserva")
    assert inv.indexador == "Sem rendimento"
    assert inv.saldo_em(date(2027, 1, 10)) == Decimal("1000.00")


def test_nova_estrategia_funciona_sem_editar_investimento(conta, cat):
    # Open/Closed: uma regra nova é só uma classe nova.
    class RendimentoFixoPorMes(EstrategiaRendimento):
        descricao = "R$ 10 por mês"

        def calcular_saldo(self, valor_aplicado, meses):
            return Decimal(str(valor_aplicado)) + 10 * meses

    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "Teste",
                       estrategia_rendimento=RendimentoFixoPorMes())
    assert inv.saldo_em(date(2026, 4, 10)) == Decimal("1030.0")


# ---------------- Correção monetária ----------------

def test_ipca_e_inpc_sao_a_mesma_regra_com_series_diferentes():
    ipca = CorrecaoIndiceAcumulado("IPCA", [Decimal("0.004"), Decimal("0.005"), Decimal("0.003")])
    inpc = CorrecaoIndiceAcumulado("INPC", [Decimal("0.003"), Decimal("0.004"), Decimal("0.002")])
    assert ipca.corrigir(1000, 3) == Decimal("1012.05")
    assert inpc.corrigir(1000, 3) == Decimal("1009.03")
    assert ipca.descricao == "Correção pelo IPCA"


def test_selic_soma_as_taxas_e_aplica_um_por_cento_no_ultimo_mes():
    selic = CorrecaoSelic([Decimal("0.01"), Decimal("0.01"), Decimal("0.01")])
    assert selic.corrigir(1000, 3) == Decimal("1030.00")
    assert selic.corrigir(1000, 1) == Decimal("1010.00")


def test_percentual_acumulado_do_indice():
    ipca = CorrecaoIndiceAcumulado("IPCA", [Decimal("0.005")] * 12)
    assert ipca.percentual_acumulado(12) == Decimal("6.17")


def test_correcao_sem_variacoes_suficientes_lanca_erro():
    ipca = CorrecaoIndiceAcumulado("IPCA", [Decimal("0.005")])
    with pytest.raises(ValueError, match="Faltam variações"):
        ipca.corrigir(1000, 2)


def test_correcao_exige_ao_menos_uma_variacao():
    with pytest.raises(ValueError):
        CorrecaoIndiceAcumulado("IPCA", [])


def test_ganho_real_desconta_a_inflacao_do_rendimento(conta, cat):
    inv = Investimento(1000.0, date(2026, 1, 10), conta, cat, "CDB Pré",
                       estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")))
    ipca = CorrecaoIndiceAcumulado("IPCA", [Decimal("0.005")] * 12)
    # 1126,83 de saldo - 1061,68 (os 1000 corrigidos pela inflação)
    assert inv.ganho_real(ipca, date(2027, 1, 10)) == Decimal("65.15")


# ---------------- Juros de atraso na ContaRecorrente ----------------

def _conta_de_luz(conta, pago_em):
    return ContaRecorrente(
        valor_pago=200.0,
        data_vencimento=date(2026, 10, 10),
        mes_competencia=9,
        ano_competencia=2026,
        data_pagamento=pago_em,
        conta=conta,
        forma_pagamento=Pix(),
        categoria=Categoria.criar_ou_obter("Moradia"),
    )


def test_juros_de_atraso_dependem_da_estrategia_passada(conta):
    luz = _conta_de_luz(conta, date(2027, 1, 8))  # 90 dias = 3 meses comerciais
    assert luz.dias_atraso == 90
    assert luz.calcular_juros_atraso(JurosSimples()) == Decimal("6.00")
    assert luz.calcular_juros_atraso(JurosCompostos()) == Decimal("6.06")


def test_conta_paga_em_dia_nao_tem_juros(conta):
    luz = _conta_de_luz(conta, date(2026, 10, 10))
    assert luz.calcular_juros_atraso(JurosCompostos()) == Decimal("0.00")


def test_correcao_rejeita_valor_ou_meses_negativos():
    ipca = CorrecaoIndiceAcumulado("IPCA", [Decimal("0.005")])
    with pytest.raises(ValueError):
        ipca.corrigir(-100, 1)
    with pytest.raises(ValueError):
        ipca.corrigir(100, -1)
