"""Orçamento: limite mensal de uma categoria e a regra de quando ele estoura."""
from decimal import Decimal

import pytest

from financeiro.dominio.orcamento import Orcamento


@pytest.mark.parametrize("categoria, limite, mensagem", [
    ("", Decimal("100"), "precisa de uma categoria"),
    ("   ", Decimal("100"), "precisa de uma categoria"),
    ("Moradia", Decimal("0"), "maior que zero"),
    ("Moradia", Decimal("-5"), "maior que zero"),
])
def test_orcamento_invalido_e_recusado(categoria, limite, mensagem):
    with pytest.raises(ValueError, match=mensagem):
        Orcamento(categoria, limite)


def test_limite_vira_decimal_exato():
    assert Orcamento("Moradia", 1400.10).limite_mensal == Decimal("1400.1")


def test_gastar_exatamente_o_limite_nao_estoura():
    orcamento = Orcamento("Moradia", Decimal("1400"))
    assert not orcamento.estourado_com(Decimal("1400"))
    assert orcamento.estourado_com(Decimal("1400.01"))


def test_so_o_lancamento_que_cruza_o_limite_estoura_o_orcamento():
    orcamento = Orcamento("Moradia", Decimal("1400"))
    assert not orcamento.foi_estourado_por(Decimal("1200"), gasto_no_mes=Decimal("1200"))
    assert orcamento.foi_estourado_por(Decimal("215.30"), gasto_no_mes=Decimal("1415.30"))
    # já estava estourado antes deste: não é um estouro novo
    assert not orcamento.foi_estourado_por(Decimal("50"), gasto_no_mes=Decimal("1465.30"))


def test_mensagem_de_estouro_em_reais():
    mensagem = Orcamento("Moradia", Decimal("1400")).mensagem_de_estouro(Decimal("1415.30"), 10, 2026)
    assert mensagem == ("Orçamento de Moradia estourado em 10/2026: gasto R$ 1.415,30 de R$ 1.400,00 "
                        "(R$ 15,30 acima).")
