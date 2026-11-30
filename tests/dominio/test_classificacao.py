"""Chain of Responsibility: cada elo classifica ou repassa ao próximo.

Os elos são testados sozinhos e depois em corrente, para mostrar o que a ordem muda.
"""
from datetime import date
from decimal import Decimal

import pytest

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.classificacao import (
    CATEGORIA_PROVISORIA,
    CategoriaProvisoria,
    Classificacao,
    PorHistorico,
    PorPalavraChave,
    RegraDeClassificacao,
    montar_corrente,
)
from financeiro.dominio.conciliador import PREFIXO_OBSERVACAO
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.extrato import ItemExtrato
from financeiro.dominio.forma_pagamento import Transferencia
from financeiro.dominio.lancamento import Despesa
from financeiro.infraestrutura.repositorios_memoria import RepositorioContaMemoria, RepositorioLancamentoMemoria

PALAVRAS = {"farmácia": "Saúde", "tarifa": "Tarifas Bancárias", "fatura": "Cartão de Crédito"}


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


def _item(descricao, valor="-45"):
    return ItemExtrato("T1", date(2026, 11, 12), Decimal(valor), descricao)


@pytest.fixture
def historico():
    """Um repositório com um movimento do extrato que a pessoa já classificou como 'Saúde'."""
    contas, lancamentos = RepositorioContaMemoria(), RepositorioLancamentoMemoria()
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("1000"))
    contas.adicionar(conta)

    def lancar(descricao, categoria):
        despesa = Despesa(Decimal("10"), date(2026, 10, 1), conta, Transferencia(),
                          Categoria.criar_ou_obter(categoria), observacao=PREFIXO_OBSERVACAO + descricao)
        lancamentos.adicionar(despesa)
        return despesa

    lancar("Assinatura Spotify", CATEGORIA_PROVISORIA)       # ainda não decidido: não conta
    lancar("Assinatura Spotify", "Lazer")
    lancar("Tarifa de serviço", "Assinaturas")               # a pessoa discorda da palavra-chave
    return lancamentos, lancar


class EloEspiao(RegraDeClassificacao):
    """Um elo que nunca decide e anota que foi consultado."""

    nome = "espião"

    def __init__(self):
        super().__init__()
        self.consultado = False

    def _tentar(self, item):
        self.consultado = True
        return None


# ---------- cada elo sozinho ----------

def test_palavra_chave_ignora_acento_e_maiusculas():
    regra = PorPalavraChave(PALAVRAS)
    assert regra.classificar(_item("Transferência enviada pelo Pix - FARMACIA Central")) == \
        Classificacao("Saúde", "palavra-chave")


def test_palavra_chave_segue_a_ordem_do_dicionario():
    regra = PorPalavraChave({"fatura": "Cartão de Crédito", "tarifa": "Tarifas Bancárias"})
    assert regra.classificar(_item("Tarifa sobre fatura atrasada")).categoria == "Cartão de Crédito"


def test_palavra_chave_sem_regras_e_recusada():
    with pytest.raises(ValueError, match="pelo menos uma"):
        PorPalavraChave({})


def test_historico_repete_a_decisao_mais_recente_e_ignora_a_provisoria(historico):
    lancamentos, lancar = historico
    regra = PorHistorico(lancamentos)
    regra.encadear(CategoriaProvisoria())
    assert regra.classificar(_item("assinatura spotify")) == Classificacao("Lazer", "histórico")
    lancar("Assinatura Spotify", "Streaming")
    assert regra.classificar(_item("Assinatura Spotify")).categoria == "Streaming"


def test_historico_so_olha_lancamentos_vindos_do_extrato(historico):
    lancamentos, _ = historico
    regra = PorHistorico(lancamentos)
    regra.encadear(CategoriaProvisoria())
    # nenhum lançamento do extrato tem essa descrição
    assert regra.classificar(_item("Mercado Bom Preço")).regra == "sem regra"


def test_provisoria_sempre_decide():
    assert CategoriaProvisoria().classificar(_item("qualquer coisa")) == Classificacao(CATEGORIA_PROVISORIA, "sem regra")


# ---------- a corrente ----------

def test_corrente_passa_adiante_ate_alguem_decidir():
    corrente = montar_corrente(PorPalavraChave(PALAVRAS), CategoriaProvisoria())
    assert corrente.classificar(_item("Tarifa de serviço")).categoria == "Tarifas Bancárias"
    assert corrente.classificar(_item("Compra no débito - Padaria")) == Classificacao(CATEGORIA_PROVISORIA, "sem regra")


def test_quem_decide_interrompe_a_corrente():
    espiao = EloEspiao()
    corrente = montar_corrente(PorPalavraChave(PALAVRAS), espiao, CategoriaProvisoria())
    corrente.classificar(_item("Pagamento de fatura"))
    assert espiao.consultado is False


def test_a_ordem_da_corrente_decide_quem_vence(historico):
    """A pessoa já disse que 'Tarifa de serviço' é 'Assinaturas': o histórico vem antes da regra fixa."""
    lancamentos, _ = historico
    historico_primeiro = montar_corrente(PorHistorico(lancamentos), PorPalavraChave(PALAVRAS), CategoriaProvisoria())
    palavra_primeiro = montar_corrente(PorPalavraChave(PALAVRAS), PorHistorico(lancamentos), CategoriaProvisoria())
    assert historico_primeiro.classificar(_item("Tarifa de serviço")) == Classificacao("Assinaturas", "histórico")
    assert palavra_primeiro.classificar(_item("Tarifa de serviço")) == Classificacao("Tarifas Bancárias", "palavra-chave")


def test_corrente_sem_elo_final_falha_com_mensagem_clara():
    corrente = montar_corrente(PorPalavraChave(PALAVRAS))
    with pytest.raises(LookupError, match="CategoriaProvisoria"):
        corrente.classificar(_item("Padaria"))


def test_corrente_vazia_e_recusada():
    with pytest.raises(ValueError):
        montar_corrente()
