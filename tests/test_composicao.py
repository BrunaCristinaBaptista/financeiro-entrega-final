"""A raiz de composição monta o sistema com duas configurações de armazenamento."""
from datetime import date
from decimal import Decimal

import pytest

import main
from financeiro.composicao import ARMAZENAMENTOS, montar_aplicacao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import StatusConciliacao
from financeiro.dominio.extrato import Banco
from financeiro.dominio.forma_pagamento import Pix

EXTRATO = main.EXTRATO


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.mark.parametrize("armazenamento", ARMAZENAMENTOS)
def test_aplicacao_montada_executa_o_fluxo_completo(armazenamento, tmp_path):
    app = montar_aplicacao(armazenamento, formato_relatorio="md")
    try:
        conta_id = main.cadastrar_cenario(app)
        resultado = app.conciliar_extrato.executar(EXTRATO, Banco.NUBANK, conta_id, main.INICIO, main.FIM,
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
    finally:
        app_nova.fechar()


def test_em_memoria_uma_nova_montagem_comeca_vazia():
    app = montar_aplicacao("memoria")
    app.cadastrar_conta.executar("Nubank", Decimal("100"), instituicao="Nubank")
    assert montar_aplicacao("memoria").listar_contas.executar() == []


@pytest.mark.parametrize("parametros, mensagem", [
    ({"armazenamento": "postgres"}, "Armazenamento desconhecido"),
    ({"formato_relatorio": "pdf"}, "Formato de relatório desconhecido"),
])
def test_configuracao_desconhecida_e_recusada(parametros, mensagem):
    with pytest.raises(ValueError, match=mensagem):
        montar_aplicacao(**parametros)


# ---------- main.py: rodar o programa duas vezes ----------

def test_main_rodado_duas_vezes_nao_cadastra_de_novo(tmp_path, capsys):
    banco = str(tmp_path / "financeiro.db")
    main.executar("sqlite", banco, "md", tmp_path / "saida", lancar_pendencias=False)
    primeira = capsys.readouterr().out
    Categoria.limpar_cadastros()
    main.executar("sqlite", banco, "md", tmp_path / "saida", lancar_pendencias=False)
    segunda = capsys.readouterr().out

    assert "Banco vazio: cenário de outubro/2026 cadastrado." in primeira
    assert "Dados encontrados no banco" in segunda
    assert "saldo R$ 3.844,80" in primeira and "saldo R$ 3.844,80" in segunda
    assert segunda.count("Conta 1 -") == 1


def test_main_com_lancar_pendencias_concilia_tudo_na_execucao_seguinte(tmp_path, capsys):
    banco = str(tmp_path / "financeiro.db")
    main.executar("sqlite", banco, "md", tmp_path, lancar_pendencias=True)
    assert "3 movimentos do extrato lançados como 'A Classificar'." in capsys.readouterr().out
    Categoria.limpar_cadastros()
    main.executar("sqlite", banco, "md", tmp_path, lancar_pendencias=False)
    saida = capsys.readouterr().out
    assert "No extrato, mas não lançados: 0" in saida
    assert "saldo R$ 3.466,90" in saida  # 3844,80 - 45 - 320 - 12,90
