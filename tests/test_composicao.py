"""A raiz de composição monta o sistema: duas configurações de armazenamento, as
inscrições no barramento, a falha isolada e a corrente de classificação, de ponta a ponta."""
from datetime import date
from decimal import Decimal

import pytest

from financeiro.composicao import ARMAZENAMENTOS, montar_aplicacao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import StatusConciliacao
from financeiro.dominio.eventos import LancamentoRegistrado
from financeiro.dominio.extrato import Banco, ItemExtrato
from financeiro.dominio.forma_pagamento import Pix
from financeiro.entrada.cenario import (
    EXTRATO_OUTUBRO,
    FIM,
    INICIO,
    ORCAMENTOS,
    CanalDeAlertasForaDoAr,
    cadastrar_outubro,
)


@pytest.mark.parametrize("armazenamento", ARMAZENAMENTOS)
def test_aplicacao_montada_executa_o_fluxo_completo(armazenamento, tmp_path):
    app = montar_aplicacao(armazenamento, formato_relatorio="md", saida_alertas=lambda m: None)
    try:
        conta_id = cadastrar_outubro(app)
        resultado = app.conciliar_extrato.executar(EXTRATO_OUTUBRO, Banco.NUBANK, conta_id, INICIO, FIM,
                                                   tolerancia_dias=1)
        caminho = app.gerar_relatorio_mensal.executar(10, 2026, tmp_path, resultado)
    finally:
        app.fechar()

    assert resultado.status is StatusConciliacao.PENDENTE
    assert len(resultado.conciliados) == 6
    assert [i.descricao_bruta for i in resultado.pendentes_no_extrato] == [
        "Transferência enviada pelo Pix - Farmácia Central", "Pagamento de fatura", "Tarifa de serviço"]
    assert [m.descricao for m in resultado.pendentes_no_sistema] == ["Venda que o cliente ainda não pagou"]
    assert "| Conciliados | 6 |" in caminho.read_text(encoding="utf-8")


def test_com_sqlite_em_arquivo_os_dados_sobrevivem_a_uma_nova_montagem(tmp_path):
    banco = str(tmp_path / "financeiro.db")
    app = montar_aplicacao("sqlite", banco)
    conta = app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    app.registrar_despesa.executar(conta.id, Decimal("30"), date(2026, 10, 2), Pix(), "Mercado")
    app.fechar()

    Categoria.limpar_cadastros()
    app_nova = montar_aplicacao("sqlite", banco)
    try:
        [relida] = app_nova.listar_contas.executar()
        assert (relida.id, relida.saldo_atual) == (conta.id, Decimal("70"))
        assert len(app_nova.listar_auditoria.executar()) == 1  # a trilha também foi guardada
    finally:
        app_nova.fechar()


def test_em_memoria_uma_nova_montagem_comeca_vazia():
    app = montar_aplicacao("memoria")
    app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    assert montar_aplicacao("memoria").listar_contas.executar() == []


@pytest.mark.parametrize("parametros, mensagem", [
    ({"armazenamento": "postgres"}, "Armazenamento desconhecido"),
    ({"formato_relatorio": "pdf"}, "Formato de relatório desconhecido"),
    ({"orcamentos": {"Moradia": Decimal("0")}}, "maior que zero"),
])
def test_configuracao_desconhecida_ou_invalida_e_recusada(parametros, mensagem):
    with pytest.raises(ValueError, match=mensagem):
        montar_aplicacao(**parametros)


# ---------- eventos de ponta a ponta ----------

def test_o_alerta_de_orcamento_sai_uma_vez_pelo_canal_configurado():
    alertas = []
    app = montar_aplicacao("memoria", orcamentos=ORCAMENTOS, saida_alertas=alertas.append)
    cadastrar_outubro(app)
    assert alertas == ["[ALERTA] Orçamento de Moradia estourado em 10/2026: "
                       "gasto R$ 1.415,30 de R$ 1.400,00 (R$ 15,30 acima)."]


def test_nova_reacao_entra_sem_tocar_nos_casos_de_uso():
    app = montar_aplicacao("memoria")
    avisos = []
    app.barramento.inscrever(LancamentoRegistrado, lambda evento: avisos.append(evento.valor))
    conta = app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    app.registrar_receita.executar(conta.id, Decimal("10"), date(2026, 10, 1), "Salário")
    assert avisos == [Decimal("10")]


@pytest.mark.parametrize("armazenamento", ARMAZENAMENTOS)
def test_reacao_que_falha_e_isolada_e_registrada(armazenamento):
    """O canal de alertas cai: a despesa continua guardada, quem registrou não recebe erro,
    e a falha fica na auditoria (e no log) para alguém ver."""
    falhas_no_log = []
    app = montar_aplicacao(armazenamento, orcamentos=ORCAMENTOS, notificador=CanalDeAlertasForaDoAr(),
                           registrar_falha=falhas_no_log.append)
    conta = app.cadastrar_conta.executar("Nubank", Decimal("2000"), instituicao="Nubank")
    app.registrar_despesa.executar(conta.id, Decimal("1200"), date(2026, 10, 3), Pix(), "Moradia")
    luz = app.registrar_despesa.executar(conta.id, Decimal("215.30"), date(2026, 10, 5), Pix(), "Moradia")

    assert [l.id for l in app.listar_lancamentos_do_mes.executar(10, 2026).lancamentos][-1] == luz.id
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("584.70")
    trilha = app.listar_auditoria.executar()
    assert trilha[-2].startswith(f"LancamentoRegistrado: lançamento {luz.id} (Despesa)")
    assert trilha[-1] == ("FALHA: AlertarOrcamentoEstourado não tratou LancamentoRegistrado "
                          "(ConnectionError: canal de alertas indisponível)")
    assert falhas_no_log == [trilha[-1]]


def test_a_falha_de_uma_reacao_nao_impede_as_seguintes():
    app = montar_aplicacao("memoria", registrar_falha=lambda m: None)
    depois = []

    def quebra(evento):
        raise RuntimeError("quebrei")

    app.barramento.inscrever(LancamentoRegistrado, quebra)
    app.barramento.inscrever(LancamentoRegistrado, depois.append)
    conta = app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    app.registrar_receita.executar(conta.id, Decimal("10"), date(2026, 10, 1), "Salário")
    assert len(depois) == 1
    assert app.listar_auditoria.executar()[-1].startswith("FALHA: quebra não tratou")


# ---------- a corrente de classificação de ponta a ponta ----------

def test_a_classificacao_que_voce_corrigiu_vale_no_proximo_extrato_mesmo_depois_de_reiniciar(tmp_path):
    banco = str(tmp_path / "financeiro.db")
    tarifa_outubro = ItemExtrato("T-10", date(2026, 10, 28), Decimal("-12.90"), "Tarifa de serviço")
    tarifa_novembro = ItemExtrato("T-11", date(2026, 11, 28), Decimal("-12.90"), "Tarifa de serviço")

    app = montar_aplicacao("sqlite", banco)
    conta = app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    [outubro] = app.lancar_pendencias_do_extrato.executar(conta.id, [tarifa_outubro])
    assert (outubro.lancamento.categoria.nome, outubro.classificacao.regra) == ("Tarifas Bancárias", "palavra-chave")
    app.reclassificar_lancamento.executar(outubro.lancamento.id, "Assinaturas")  # a pessoa discorda
    app.fechar()

    Categoria.limpar_cadastros()
    app = montar_aplicacao("sqlite", banco)
    try:
        [novembro] = app.lancar_pendencias_do_extrato.executar(conta.id, [tarifa_novembro])
        assert (novembro.lancamento.categoria.nome, novembro.classificacao.regra) == ("Assinaturas", "histórico")
    finally:
        app.fechar()
