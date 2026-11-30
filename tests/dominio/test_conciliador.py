from datetime import date
from decimal import Decimal
import pytest
from financeiro.dominio.cartao import Cartao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import ConciliadorBancario, StatusConciliacao
from financeiro.dominio.extrato import ItemExtrato
from financeiro.dominio.conta import CarteiraFisica, ContaBancaria
from financeiro.dominio.forma_pagamento import CartaoCredito, Dinheiro, Pix
from financeiro.dominio.lancamento import Despesa, Investimento, Receita


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def conta_nubank():
    return ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=3000.0)


@pytest.fixture
def categoria_geral():
    return Categoria.criar_ou_obter("Geral")


def item(id_, dia, valor, descricao="MOVIMENTO"):
    return ItemExtrato(id_transacao=id_, data=date(2026, 10, dia), valor=valor, descricao_bruta=descricao)


def conciliar(conta, lancamentos, extrato, tolerancia=0, cartoes=()):
    conciliador = ConciliadorBancario(conta=conta, tolerancia_dias=tolerancia)
    conciliador.sincronizar_lancamentos(lancamentos)
    conciliador.sincronizar_faturas(cartoes)
    conciliador.carregar_extrato(extrato)
    return conciliador.conciliar()


# ---------- casos da entrega anterior ----------

def test_conciliacao_total_quando_todos_lancamentos_batem(conta_nubank, categoria_geral):
    l1 = Receita(valor=1000.0, data=date(2026, 10, 1), conta=conta_nubank, categoria=categoria_geral)
    d1 = Despesa(valor=50.0, data=date(2026, 10, 2), conta=conta_nubank, forma_pagamento=Pix(), categoria=categoria_geral)

    resultado = conciliar(conta_nubank, [l1, d1], [item("TX001", 1, 1000.0), item("TX002", 2, -50.0)])

    assert resultado.status is StatusConciliacao.CONCILIADO
    assert resultado.total_pendencias == 0
    assert len(resultado.conciliados) == 2


def test_detecta_movimentacoes_nao_lancadas_no_extrato(conta_nubank, categoria_geral):
    l1 = Receita(valor=500.0, data=date(2026, 10, 1), conta=conta_nubank, categoria=categoria_geral)
    extrato = [item("TX001", 1, 500.0), item("TX002", 2, -35.0, "FARMACIA"), item("TX003", 3, -120.0, "POSTO")]

    resultado = conciliar(conta_nubank, [l1], extrato)

    assert resultado.status is StatusConciliacao.PENDENTE
    assert resultado.pendentes_no_extrato == [extrato[1], extrato[2]]
    assert resultado.pendentes_no_sistema == []


def test_gerar_lancamento_sugerido_para_despesa_e_receita(conta_nubank, categoria_geral):
    conciliador = ConciliadorBancario(conta=conta_nubank)
    cat_pendente = Categoria.criar_ou_obter("A Classificar")

    despesa_sugerida = conciliador.gerar_lancamento_sugerido(item("TX010", 2, -45.0, "PADARIA"), cat_pendente)
    receita_sugerida = conciliador.gerar_lancamento_sugerido(item("TX011", 3, 150.0, "PIX"), cat_pendente)

    assert isinstance(despesa_sugerida, Despesa)
    assert despesa_sugerida.valor == Decimal("45.0")
    assert isinstance(receita_sugerida, Receita)
    assert receita_sugerida.valor == Decimal("150.0")
    assert receita_sugerida.categoria == cat_pendente


def test_impede_itens_duplicados_no_extrato(conta_nubank):
    conciliador = ConciliadorBancario(conta=conta_nubank)
    with pytest.raises(ValueError, match="Transação duplicada"):
        conciliador.carregar_extrato([item("TX_REPETIDA", 1, 100.0), item("TX_REPETIDA", 1, 100.0)])


# ---------- os dois lados da conciliação ----------

def test_detecta_lancamento_do_sistema_que_nao_aconteceu_no_banco(conta_nubank, categoria_geral):
    venda = Receita(valor=200.0, data=date(2026, 10, 30), conta=conta_nubank, categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [venda], [])
    assert resultado.pendentes_no_sistema == [venda]
    assert resultado.status is StatusConciliacao.PENDENTE


def test_mesmo_valor_mas_sentido_diferente_nao_concilia(conta_nubank, categoria_geral):
    entrada = Receita(valor=80.0, data=date(2026, 10, 5), conta=conta_nubank, categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [entrada], [item("TX1", 5, -80.0)])
    assert resultado.conciliados == []
    assert resultado.total_pendencias == 2


def test_lancamentos_de_outra_conta_sao_ignorados(conta_nubank, categoria_geral):
    outra = ContaBancaria(nome="Inter", instituicao="Inter", saldo_inicial=500.0)
    da_outra_conta = Receita(valor=10.0, data=date(2026, 10, 1), conta=outra, categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [da_outra_conta], [])
    assert resultado.pendentes_no_sistema == []


# ---------- tolerância de data ----------

def test_sem_tolerancia_um_dia_de_diferenca_fica_pendente(conta_nubank, categoria_geral):
    pix = Receita(valor=150.0, data=date(2026, 10, 20), conta=conta_nubank, categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [pix], [item("TX1", 21, 150.0)])
    assert resultado.total_pendencias == 2


def test_com_tolerancia_concilia_e_informa_a_diferenca(conta_nubank, categoria_geral):
    pix = Receita(valor=150.0, data=date(2026, 10, 20), conta=conta_nubank, categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [pix], [item("TX1", 21, 150.0)], tolerancia=1)
    assert resultado.status is StatusConciliacao.CONCILIADO
    assert resultado.conciliados[0].dias_de_diferenca == 1


def test_par_exato_tem_preferencia_sobre_par_aproximado(conta_nubank, categoria_geral):
    dia_10 = Despesa(valor=30.0, data=date(2026, 10, 10), conta=conta_nubank, forma_pagamento=Pix(), categoria=categoria_geral)
    dia_11 = Despesa(valor=30.0, data=date(2026, 10, 11), conta=conta_nubank, forma_pagamento=Pix(), categoria=categoria_geral)
    # O item do dia 11 poderia casar com o lançamento do dia 10 (1 dia de tolerância),
    # mas precisa ficar com o do dia 11, senão o item do dia 10 ficaria sem par.
    resultado = conciliar(conta_nubank, [dia_10, dia_11], [item("A", 11, -30.0), item("B", 10, -30.0)], tolerancia=1)
    assert resultado.status is StatusConciliacao.CONCILIADO
    assert all(par.dias_de_diferenca == 0 for par in resultado.conciliados)


def test_tolerancia_negativa_e_rejeitada(conta_nubank):
    with pytest.raises(ValueError):
        ConciliadorBancario(conta_nubank, tolerancia_dias=-1)


# ---------- cartão de crédito, investimento e dinheiro ----------

def test_compras_no_credito_ficam_fora_e_a_fatura_paga_e_conciliada(conta_nubank, categoria_geral):
    cartao = Cartao(nome="Nu Roxinho", limite=1000.0, dia_fechamento=25, conta_pagamento=conta_nubank)
    c1 = Despesa(valor=80.0, data=date(2026, 9, 5), conta=conta_nubank, forma_pagamento=CartaoCredito(cartao), categoria=categoria_geral)
    c2 = Despesa(valor=40.0, data=date(2026, 9, 7), conta=conta_nubank, forma_pagamento=CartaoCredito(cartao), categoria=categoria_geral)
    cartao.fatura(9, 2026).pagar(date(2026, 10, 15))

    resultado = conciliar(conta_nubank, [c1, c2], [item("FAT", 15, -120.0, "PAGAMENTO DE FATURA")], cartoes=[cartao])

    assert resultado.status is StatusConciliacao.CONCILIADO
    assert resultado.conciliados[0].movimento.descricao == "Fatura Nu Roxinho 09/2026"


def test_fatura_ainda_nao_paga_nao_entra_na_conciliacao(conta_nubank, categoria_geral):
    cartao = Cartao(nome="Nu Roxinho", limite=1000.0, dia_fechamento=25, conta_pagamento=conta_nubank)
    Despesa(valor=80.0, data=date(2026, 10, 5), conta=conta_nubank, forma_pagamento=CartaoCredito(cartao), categoria=categoria_geral)
    resultado = conciliar(conta_nubank, [], [], cartoes=[cartao])
    assert resultado.status is StatusConciliacao.CONCILIADO


def test_investimento_e_conciliado_como_saida(conta_nubank, categoria_geral):
    aplicacao = Investimento(valor_aplicado=500.0, data_aplicacao=date(2026, 10, 10), conta=conta_nubank,
                             categoria=categoria_geral, produto="RDB")
    resultado = conciliar(conta_nubank, [aplicacao], [item("RDB", 10, -500.0, "APLICACAO RDB")])
    assert resultado.status is StatusConciliacao.CONCILIADO


def test_despesa_em_dinheiro_nunca_vai_para_a_conciliacao(categoria_geral):
    carteira = CarteiraFisica(nome="Bolso", saldo_inicial=100.0)
    gasto = Despesa(valor=20.0, data=date(2026, 10, 1), conta=carteira, forma_pagamento=Dinheiro(), categoria=categoria_geral)
    assert gasto.data_movimento_bancario is None
