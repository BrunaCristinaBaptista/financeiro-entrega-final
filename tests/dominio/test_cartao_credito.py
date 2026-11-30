from datetime import date
from decimal import Decimal
import pytest
from financeiro.dominio.cartao import Cartao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import CarteiraFisica, ContaBancaria
from financeiro.dominio.fechamento import Fechamento
from financeiro.dominio.forma_pagamento import CartaoCredito, CartaoDebito, Dinheiro, Pix
from financeiro.dominio.lancamento import Despesa, GastoFixo


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def conta():
    return ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=1000.0)


@pytest.fixture
def cartao(conta):
    return Cartao(nome="Nu Roxinho", limite=500.0, dia_fechamento=25, conta_pagamento=conta)


@pytest.fixture
def cat():
    return Categoria.criar_ou_obter("Geral")


def compra(valor, dia, conta, cartao, cat, mes=10):
    return Despesa(valor=valor, data=date(2026, mes, dia), conta=conta,
                   forma_pagamento=CartaoCredito(cartao), categoria=cat)


# ---------- Cada forma de pagamento decide o que acontece com o dinheiro ----------

def test_pix_e_debito_tiram_o_valor_da_conta_na_hora(conta, cat):
    Despesa(valor=30.0, data=date(2026, 10, 1), conta=conta, forma_pagamento=Pix(), categoria=cat)
    Despesa(valor=20.0, data=date(2026, 10, 1), conta=conta, forma_pagamento=CartaoDebito(), categoria=cat)
    assert conta.saldo_atual == Decimal("950.0")


def test_dinheiro_tira_o_valor_da_carteira(cat):
    carteira = CarteiraFisica(nome="Bolso", saldo_inicial=100.0)
    Despesa(valor=40.0, data=date(2026, 10, 1), conta=carteira, forma_pagamento=Dinheiro(), categoria=cat)
    assert carteira.saldo_atual == Decimal("60.0")


def test_compra_no_credito_nao_mexe_no_saldo_e_consome_limite(conta, cartao, cat):
    compra(200.0, 5, conta, cartao, cat)
    assert conta.saldo_atual == Decimal("1000.0")
    assert cartao.limite_disponivel == Decimal("300.0")


# ---------- Cartão e fatura ----------

def test_limite_e_acumulado_entre_compras(conta, cartao, cat):
    # Era o bug da primeira entrega: cada compra era comparada com o limite total.
    compra(200.0, 5, conta, cartao, cat)
    with pytest.raises(ValueError, match="Limite insuficiente"):
        compra(400.0, 6, conta, cartao, cat)


def test_compra_recusada_nao_entra_na_fatura(conta, cartao, cat):
    with pytest.raises(ValueError):
        compra(600.0, 5, conta, cartao, cat)
    assert cartao.fatura(10, 2026).total == 0
    assert cartao.limite_disponivel == Decimal("500.0")


def test_compra_guarda_a_fatura_em_que_entrou(conta, cartao, cat):
    despesa = compra(100.0, 10, conta, cartao, cat)
    fatura = despesa.forma_pagamento.fatura
    assert (fatura.mes, fatura.ano) == (10, 2026)


def test_compra_apos_fechamento_vai_para_fatura_do_mes_seguinte(conta, cartao, cat):
    compra(100.0, 10, conta, cartao, cat)
    compra(50.0, 25, conta, cartao, cat)
    assert cartao.fatura(10, 2026).total == Decimal("100.0")
    assert cartao.fatura(11, 2026).total == Decimal("50.0")


def test_compra_em_dezembro_apos_fechamento_vai_para_janeiro(conta, cartao, cat):
    compra(80.0, 28, conta, cartao, cat, mes=12)
    assert cartao.fatura(1, 2027).total == Decimal("80.0")


def test_pagar_fatura_debita_conta_e_libera_limite(conta, cartao, cat):
    compra(300.0, 5, conta, cartao, cat)
    cartao.fatura(10, 2026).pagar(date(2026, 11, 3))
    assert conta.saldo_atual == Decimal("700.0")
    assert cartao.limite_disponivel == Decimal("500.0")
    assert cartao.fatura(10, 2026).paga


def test_nao_paga_a_mesma_fatura_duas_vezes(conta, cartao, cat):
    compra(100.0, 5, conta, cartao, cat)
    cartao.fatura(10, 2026).pagar(date(2026, 11, 3))
    with pytest.raises(ValueError, match="já foi paga"):
        cartao.fatura(10, 2026).pagar(date(2026, 11, 4))


def test_nao_paga_fatura_vazia(cartao):
    with pytest.raises(ValueError, match="Não há valor"):
        cartao.fatura(10, 2026).pagar(date(2026, 11, 3))


def test_pagar_fatura_sem_saldo_falha_e_mantem_fatura_em_aberto(cat):
    conta_pobre = ContaBancaria(nome="Inter", instituicao="Inter", saldo_inicial=50.0)
    cartao = Cartao("Inter Gold", 500.0, 25, conta_pobre)
    compra(200.0, 5, conta_pobre, cartao, cat)
    with pytest.raises(ValueError, match="Saldo insuficiente"):
        cartao.fatura(10, 2026).pagar(date(2026, 11, 3))
    assert not cartao.fatura(10, 2026).paga


def test_compra_no_credito_exige_a_conta_que_paga_a_fatura(cartao, cat):
    outra = ContaBancaria(nome="Inter", instituicao="Inter", saldo_inicial=100.0)
    with pytest.raises(ValueError, match="deve ser lançada na conta"):
        Despesa(valor=10.0, data=date(2026, 10, 1), conta=outra,
                forma_pagamento=CartaoCredito(cartao), categoria=cat)


@pytest.mark.parametrize("limite, dia", [(0, 10), (-1, 10), (500, 0), (500, 29)])
def test_cartao_com_dados_invalidos_e_rejeitado(conta, limite, dia):
    with pytest.raises(ValueError):
        Cartao("Cartão", limite, dia, conta)


def test_fatura_tem_que_ser_paga_por_conta_bancaria():
    with pytest.raises(TypeError):
        Cartao("Cartão", 500.0, 10, CarteiraFisica(nome="Bolso"))


def test_parcela_de_financiamento_pode_ser_no_credito(conta, cartao, cat):
    # GastoFixo herda de Despesa, então já usa a estratégia sem nenhuma mudança.
    GastoFixo(valor_pago=150.0, valor_esperado=150.0, numero_parcela=1, total_parcelas=10,
              data=date(2026, 10, 5), conta=conta, forma_pagamento=CartaoCredito(cartao),
              categoria=cat)
    assert conta.saldo_atual == Decimal("1000.0")
    assert cartao.fatura(10, 2026).total == Decimal("150.0")


def test_compra_no_credito_conta_como_despesa_no_mes_da_compra(conta, cartao, cat):
    # Regime de competência: o gasto é de outubro, mesmo que a fatura seja paga em novembro.
    fech = Fechamento(mes=10, ano=2026)
    fech.adicionar_lancamento(compra(120.0, 5, conta, cartao, cat))
    assert fech.total_despesas == Decimal("120.0")


def test_igualdade_do_cartao_de_credito_depende_do_cartao(conta, cartao):
    outro = Cartao("Outro", 100.0, 10, conta)
    assert CartaoCredito(cartao) == CartaoCredito(cartao)
    assert CartaoCredito(cartao) != CartaoCredito(outro)
    assert CartaoCredito(cartao) != Pix()
