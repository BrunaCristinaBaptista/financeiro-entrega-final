from decimal import Decimal
import pytest
from financeiro.categoria import Categoria
from financeiro.conta import ContaBancaria
from financeiro.moeda import dinheiro, formatar_brl, formatar_percentual, para_decimal


def test_decimal_evita_o_erro_classico_do_float():
    # Em float, 0.1 + 0.2 == 0.30000000000000004
    assert 0.1 + 0.2 != 0.3
    conta = ContaBancaria(nome="Teste", instituicao="Banco", saldo_inicial=0)
    conta.creditar(0.1)
    conta.creditar(0.2)
    assert conta.saldo_atual == Decimal("0.30")


def test_valores_sao_arredondados_para_centavos_comercialmente():
    assert dinheiro("10.005") == Decimal("10.01")
    assert dinheiro("10.004") == Decimal("10.00")
    assert dinheiro(7) == Decimal("7.00")


def test_conversao_usa_o_texto_do_numero_e_nao_a_representacao_binaria():
    assert para_decimal(0.1) == Decimal("0.1")
    assert Decimal(0.1) != Decimal("0.1")


def test_booleano_nao_e_aceito_como_valor():
    with pytest.raises(TypeError):
        dinheiro(True)


def test_formatacao_brasileira_de_moeda_e_percentual():
    assert formatar_brl(Decimal("1234.5")) == "R$ 1.234,50"
    assert formatar_brl(Decimal("-80")) == "- R$ 80,00"
    assert formatar_percentual(Decimal("12.5")) == "12,50%"
