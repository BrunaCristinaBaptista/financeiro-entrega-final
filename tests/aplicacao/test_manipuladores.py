"""Cada manipulador testado SOZINHO: recebe um evento montado à mão, sem barramento nem caso de uso."""
from datetime import date
from decimal import Decimal

import pytest

from financeiro.aplicacao.manipuladores import AlertarOrcamentoEstourado, RegistrarAuditoria, descrever
from financeiro.aplicacao.portas import Notificador, RegistroAuditoria
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.lancamento import Despesa, Receita
from financeiro.dominio.orcamento import Orcamento
from financeiro.infraestrutura.repositorios_memoria import RepositorioContaMemoria, RepositorioLancamentoMemoria


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


class RegistroEmLista(RegistroAuditoria):
    def __init__(self):
        self.linhas = []

    def registrar(self, entrada):
        self.linhas.append(entrada)

    def entradas(self):
        return list(self.linhas)


class NotificadorEspiao(Notificador):
    def __init__(self):
        self.mensagens = []

    def notificar(self, mensagem):
        self.mensagens.append(mensagem)


def _registrado(**campos):
    padrao = dict(lancamento_id=1, conta_id=1, tipo="Despesa", e_despesa=True, valor=Decimal("100"),
                  data=date(2026, 10, 5), categoria="Moradia", descricao="Aluguel")
    return LancamentoRegistrado(**{**padrao, **campos})


# =====================================================================
# RegistrarAuditoria
# =====================================================================

def test_auditoria_escreve_uma_linha_com_o_nome_do_evento():
    registro = RegistroEmLista()
    RegistrarAuditoria(registro)(_registrado())
    assert registro.linhas == [
        "LancamentoRegistrado: lançamento 1 (Despesa) de R$ 100,00 em 05/10/2026, conta 1, categoria Moradia"]


def test_auditoria_serve_aos_tres_tipos_de_evento():
    registro = RegistroEmLista()
    auditar = RegistrarAuditoria(registro)
    auditar(_registrado())
    auditar(LancamentoReclassificado(1, True, Decimal("45"), date(2026, 10, 12), "A Classificar", "Saúde"))
    auditar(ExtratoConciliado(1, "Nubank", date(2026, 10, 1), date(2026, 10, 31), "Pendente", 6, 3, 1))
    assert [linha.split(":")[0] for linha in registro.linhas] == [
        "LancamentoRegistrado", "LancamentoReclassificado", "ExtratoConciliado"]
    assert registro.linhas[1].endswith("passou de A Classificar para Saúde")
    assert "6 conciliados, 3 só no extrato, 1 só no sistema" in registro.linhas[2]


def test_descrever_um_evento_desconhecido_nao_quebra():
    assert descrever("algo") == "str: algo"


# =====================================================================
# AlertarOrcamentoEstourado
# =====================================================================

@pytest.fixture
def cenario():
    """Repositório em memória com uma conta; devolve (lancar, alertar, notificador)."""
    contas, lancamentos = RepositorioContaMemoria(), RepositorioLancamentoMemoria()
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal("10000"))
    contas.adicionar(conta)
    notificador = NotificadorEspiao()
    alertar = AlertarOrcamentoEstourado([Orcamento("Moradia", Decimal("1400"))], lancamentos, notificador)

    def lancar(valor, categoria="Moradia", dia=date(2026, 10, 5), classe=Despesa):
        if classe is Despesa:
            lancamento = Despesa(Decimal(valor), dia, conta, Pix(), Categoria.criar_ou_obter(categoria))
        else:
            lancamento = classe(Decimal(valor), dia, conta, Categoria.criar_ou_obter(categoria))
        lancamentos.adicionar(lancamento)       # o evento sai depois de guardar
        return LancamentoRegistrado.de(lancamento)

    return lancar, alertar, notificador


def test_avisa_uma_vez_quando_a_despesa_cruza_o_limite(cenario):
    lancar, alertar, notificador = cenario
    alertar(lancar("1200"))
    assert notificador.mensagens == []
    alertar(lancar("215.30"))
    alertar(lancar("50"))  # já estava estourado: não repete o aviso
    assert notificador.mensagens == [
        "Orçamento de Moradia estourado em 10/2026: gasto R$ 1.415,30 de R$ 1.400,00 (R$ 15,30 acima)."]


def test_so_soma_despesas_da_mesma_categoria_e_do_mesmo_mes(cenario):
    lancar, alertar, notificador = cenario
    lancar("1000", dia=date(2026, 9, 30))                  # mês anterior
    lancar("1000", categoria="Lazer")                      # outra categoria
    lancar("5000", classe=Receita)                         # não é gasto
    alertar(lancar("500"))
    assert notificador.mensagens == []


def test_ignora_receita_e_categoria_sem_orcamento(cenario):
    lancar, alertar, notificador = cenario
    alertar(lancar("9000", classe=Receita))
    alertar(lancar("9000", categoria="Lazer"))
    assert notificador.mensagens == []


def test_reclassificar_para_a_categoria_pode_estourar(cenario):
    lancar, alertar, notificador = cenario
    lancar("1200")
    lancar("300", categoria="Moradia")  # já guardado como Moradia: simula a reclassificação feita
    alertar(LancamentoReclassificado(2, True, Decimal("300"), date(2026, 10, 5), "A Classificar", "Moradia"))
    assert len(notificador.mensagens) == 1


def test_a_falha_do_notificador_sobe_para_quem_chamou():
    """O manipulador não engole o erro: quem decide isolar é o barramento (ver test_composicao)."""

    class CanalForaDoAr(Notificador):
        def notificar(self, mensagem):
            raise ConnectionError("canal de alertas indisponível")

    lancamentos = RepositorioLancamentoMemoria()
    alertar = AlertarOrcamentoEstourado([Orcamento("Moradia", Decimal("10"))], lancamentos, CanalForaDoAr())
    conta = ContaBancaria(nome="X", instituicao="X", saldo_inicial=Decimal("100"))
    RepositorioContaMemoria().adicionar(conta)
    despesa = Despesa(Decimal("50"), date(2026, 10, 1), conta, Pix(), Categoria.criar_ou_obter("Moradia"))
    lancamentos.adicionar(despesa)
    with pytest.raises(ConnectionError):
        alertar(LancamentoRegistrado.de(despesa))
