"""Eventos de domínio: fatos imutáveis, montados a partir de um lançamento já guardado."""
from dataclasses import FrozenInstanceError
from datetime import date
from decimal import Decimal

import pytest

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import ConciliadorBancario
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.extrato import Banco, ItemExtrato
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.lancamento import ContaRecorrente, Despesa, Receita


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def conta():
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))
    conta.atribuir_id(7)
    return conta


def _guardado(lancamento, id_=1):
    lancamento.atribuir_id(id_)
    return lancamento


def test_lancamento_registrado_copia_os_dados_do_lancamento(conta):
    despesa = _guardado(Despesa(Decimal("89.90"), date(2026, 10, 8), conta, Pix(),
                                Categoria.criar_ou_obter("Alimentação"), observacao="Mercado"))
    evento = LancamentoRegistrado.de(despesa)
    assert evento == LancamentoRegistrado(
        lancamento_id=1, conta_id=7, tipo="Despesa", e_despesa=True, valor=Decimal("89.90"),
        data=date(2026, 10, 8), categoria="Alimentação", descricao="Mercado")


def test_receita_nao_e_despesa_e_subclasse_de_despesa_e(conta):
    receita = _guardado(Receita(Decimal("10"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Salário")))
    luz = _guardado(ContaRecorrente(Decimal("215.30"), date(2026, 10, 1), 9, 2026, date(2026, 10, 5), conta,
                                    Pix(), Categoria.criar_ou_obter("Moradia")), id_=2)
    assert LancamentoRegistrado.de(receita).e_despesa is False
    assert (LancamentoRegistrado.de(luz).tipo, LancamentoRegistrado.de(luz).e_despesa) == ("ContaRecorrente", True)


def test_evento_e_imutavel(conta):
    receita = _guardado(Receita(Decimal("10"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Salário")))
    evento = LancamentoRegistrado.de(receita)
    with pytest.raises(FrozenInstanceError):
        evento.valor = Decimal("999")


def test_o_fato_nao_muda_quando_o_lancamento_muda_depois(conta):
    """O evento carrega valores, não o objeto: reclassificar depois não reescreve o passado."""
    despesa = _guardado(Despesa(Decimal("50"), date(2026, 10, 2), conta, Pix(), Categoria.criar_ou_obter("Geral")))
    evento = LancamentoRegistrado.de(despesa)
    despesa.reclassificar(Categoria.criar_ou_obter("Saúde"))
    assert evento.categoria == "Geral"


def test_lancamento_sem_id_nao_vira_evento(conta):
    receita = Receita(Decimal("10"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Salário"))
    with pytest.raises(ValueError, match="já guardado"):
        LancamentoRegistrado.de(receita)


def test_lancamento_reclassificado_guarda_a_categoria_anterior_e_a_nova(conta):
    despesa = _guardado(Despesa(Decimal("45"), date(2026, 10, 12), conta, Pix(),
                                Categoria.criar_ou_obter("A Classificar")))
    despesa.reclassificar(Categoria.criar_ou_obter("Saúde"))
    evento = LancamentoReclassificado.de(despesa, "A Classificar")
    assert (evento.categoria_anterior, evento.categoria_nova, evento.e_despesa) == ("A Classificar", "Saúde", True)


def test_extrato_conciliado_resume_o_resultado(conta):
    conciliador = ConciliadorBancario(conta)
    conciliador.carregar_extrato([ItemExtrato("T1", date(2026, 10, 1), Decimal("-30"), "Tarifa")])
    evento = ExtratoConciliado.de(7, Banco.NUBANK, date(2026, 10, 1), date(2026, 10, 31), conciliador.conciliar())
    assert (evento.banco, evento.conciliados, evento.pendentes_no_extrato, evento.pendentes_no_sistema) == \
        ("Nubank", 0, 1, 0)
