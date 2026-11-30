from datetime import date
from decimal import Decimal

import pytest

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.lancamento import Despesa, GastoFixo, Investimento, Receita
from financeiro.dominio.rendimento import SemRendimento


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def conta():
    return ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))


# ---------- identidade ----------

def test_conta_e_lancamento_nascem_sem_identidade(conta):
    receita = Receita(Decimal("10"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Geral"))
    assert conta.id is None
    assert receita.id is None


def test_identidade_e_atribuida_uma_unica_vez(conta):
    conta.atribuir_id(7)
    assert conta.id == 7
    with pytest.raises(ValueError, match="já possui identidade"):
        conta.atribuir_id(8)


# ---------- reconstituir não é criar ----------

def test_criar_movimenta_o_saldo_mas_reconstituir_nao(conta):
    cat = Categoria.criar_ou_obter("Moradia")
    Despesa(Decimal("300"), date(2026, 10, 3), conta, Pix(), cat)
    assert conta.saldo_atual == Decimal("700")

    relida = Despesa.reconstituir(
        id=1, valor=Decimal("300"), data=date(2026, 10, 3), conta=conta, categoria=cat,
        forma_pagamento=Pix(), estabelecimento=None,
    )
    assert conta.saldo_atual == Decimal("700")
    assert relida.id == 1
    assert relida.valor == Decimal("300")
    assert relida.data_movimento_bancario == date(2026, 10, 3)


def test_reconstituir_exige_exatamente_os_campos_da_subclasse(conta):
    cat = Categoria.criar_ou_obter("Carro")
    with pytest.raises(TypeError, match="faltam campos \\(numero_parcela, total_parcelas, valor_esperado\\)"):
        GastoFixo.reconstituir(id=1, valor=Decimal("10"), data=date(2026, 10, 1), conta=conta,
                               categoria=cat, forma_pagamento=Pix(), estabelecimento=None)
    with pytest.raises(TypeError, match="sobram campos \\(produto\\)"):
        Receita.reconstituir(id=1, valor=Decimal("10"), data=date(2026, 10, 1), conta=conta,
                             categoria=cat, produto="CDB")


def test_investimento_reconstituido_guarda_o_saldo_atualizado(conta):
    inv = Investimento.reconstituir(
        id=3, valor=Decimal("500"), data=date(2026, 10, 10), conta=conta,
        categoria=Categoria.criar_ou_obter("Investimentos"), produto="RDB",
        estrategia_rendimento=SemRendimento(), data_vencimento=None, saldo_atualizado=Decimal("512.40"),
    )
    assert inv.rendimento_total == Decimal("12.40")
    assert conta.saldo_atual == Decimal("1000")


# ---------- reclassificar ----------

def test_reclassificar_troca_a_categoria(conta):
    despesa = Despesa(Decimal("45"), date(2026, 10, 12), conta, Pix(), Categoria.criar_ou_obter("A Classificar"))
    despesa.reclassificar(Categoria.criar_ou_obter("Saúde"))
    assert despesa.categoria.nome == "Saúde"


def test_reclassificar_exige_categoria(conta):
    despesa = Despesa(Decimal("45"), date(2026, 10, 12), conta, Pix(), Categoria.criar_ou_obter("Geral"))
    with pytest.raises(TypeError):
        despesa.reclassificar("Saúde")


# ---------- a mesma conta: identidade, não endereço do objeto ----------

def test_mesmo_objeto_e_a_mesma_conta(conta):
    assert conta.e_a_mesma_conta_que(conta)


def test_objetos_diferentes_com_o_mesmo_id_sao_a_mesma_conta(conta):
    """É o que acontece ao reler do banco: cada leitura cria um objeto novo."""
    relida = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))
    conta.atribuir_id(1)
    relida.atribuir_id(1)
    assert conta.e_a_mesma_conta_que(relida)


def test_contas_sem_identidade_so_sao_a_mesma_se_forem_o_mesmo_objeto(conta):
    outra = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))
    assert not conta.e_a_mesma_conta_que(outra)


def test_ids_diferentes_sao_contas_diferentes(conta):
    outra = ContaBancaria(nome="Nubank", instituicao="Nubank")
    conta.atribuir_id(1)
    outra.atribuir_id(2)
    assert not conta.e_a_mesma_conta_que(outra)


def test_transferir_para_a_mesma_conta_relida_do_banco_e_recusado(conta):
    relida = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))
    conta.atribuir_id(1)
    relida.atribuir_id(1)
    with pytest.raises(ValueError, match="mesma conta"):
        conta.transferir(Decimal("10"), relida)
