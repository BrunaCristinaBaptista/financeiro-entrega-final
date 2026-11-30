"""Os cenários fixos escrevem numa lista no lugar do print: o teste confere o que seria impresso."""
from financeiro.composicao import montar_aplicacao
from financeiro.entrada.cenario import (
    ORCAMENTOS,
    CanalDeAlertasForaDoAr,
    OpcoesDoCenario,
    cenario_falha_no_alerta,
    cenario_outubro,
)


def test_cenario_outubro_conta_a_historia_do_mes(tmp_path):
    linhas = []
    app = montar_aplicacao("memoria", formato_relatorio="md", orcamentos=ORCAMENTOS, saida_alertas=linhas.append)
    cenario_outubro(app, linhas.append, OpcoesDoCenario(tmp_path, lancar_pendencias=True))

    assert "Banco vazio: cadastrando o cenário de outubro/2026." in linhas
    assert any(l.startswith("[ALERTA] Orçamento de Moradia estourado") for l in linhas)
    assert "    - Tarifa de serviço -> Tarifas Bancárias (por palavra-chave)" in linhas
    assert "Nova conciliação: Pendente (9 conciliados)" in linhas
    assert (tmp_path / "relatorio_2026_10.md").exists()


def test_cenario_da_falha_mostra_o_lancamento_guardado_e_a_falha_na_auditoria():
    linhas = []
    app = montar_aplicacao("memoria", orcamentos=ORCAMENTOS, notificador=CanalDeAlertasForaDoAr(),
                           registrar_falha=lambda m: None)
    cenario_falha_no_alerta(app, linhas.append)
    assert "Saldo depois: R$ 584,70" in linhas
    assert linhas[-1].startswith("  FALHA: AlertarOrcamentoEstourado não tratou LancamentoRegistrado")
