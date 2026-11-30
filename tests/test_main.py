"""O main.py de ponta a ponta, sem teclado nem tela, sobre um arquivo SQLite temporário."""
from main import main
from tests.entrada.test_menu import Roteiro


def _rodar(*argv, entrada=None):
    linhas = []
    main(list(argv), entrada=entrada or Roteiro(), saida=linhas.append)
    return linhas


def test_cenario_rodado_duas_vezes_nao_cadastra_de_novo_e_guarda_a_auditoria(tmp_path):
    banco, saida = str(tmp_path / "financeiro.db"), str(tmp_path / "saida")
    primeira = _rodar("--banco", banco, "--saida", saida, "--formato", "md")
    segunda = _rodar("--banco", banco, "--saida", saida, "--formato", "md")

    assert "Banco vazio: cadastrando o cenário de outubro/2026." in primeira
    assert f"Dados encontrados no banco ({banco}): nada foi cadastrado de novo." in segunda
    assert "  Conta 1 - Conta Nubank: saldo R$ 3.844,80" in primeira
    assert "  Conta 1 - Conta Nubank: saldo R$ 3.844,80" in segunda
    assert sum(l.startswith("  Conta ") for l in segunda) == 1
    # o alerta só sai na primeira: na segunda, nenhuma despesa nova cruzou o limite
    assert sum(l.startswith("[ALERTA]") for l in primeira + segunda) == 1
    assert any(l.startswith("\nAuditoria (8 linhas guardadas") for l in primeira)
    assert any(l.startswith("\nAuditoria (9 linhas guardadas") for l in segunda)


def test_lancar_pendencias_concilia_tudo_na_execucao_seguinte(tmp_path):
    banco = str(tmp_path / "financeiro.db")
    _rodar("--banco", banco, "--saida", str(tmp_path), "--formato", "md", "--lancar-pendencias")
    seguinte = _rodar("--banco", banco, "--saida", str(tmp_path), "--formato", "md")
    assert "  No extrato, mas não lançados: 0" in seguinte
    assert "  Conta 1 - Conta Nubank: saldo R$ 3.466,90" in seguinte  # 3.844,80 - 45 - 320 - 12,90


def test_cenario_da_falha_nao_mexe_no_banco_da_pessoa(tmp_path):
    banco = tmp_path / "financeiro.db"
    linhas = _rodar("--cenario", "falha-no-alerta", "--banco", str(banco))
    assert any("FALHA: AlertarOrcamentoEstourado" in l for l in linhas)
    assert not banco.exists()


def test_menu_com_arquivo_guarda_os_dados_entre_duas_execucoes(tmp_path):
    banco = str(tmp_path / "financeiro.db")
    _rodar("menu", "--banco", banco,
           entrada=Roteiro("2", "Conta Nubank", "100", "Nubank",
                           "4", "1", "30", "02/10/2026", "2", "Mercado", ""))
    linhas = _rodar("menu", "--banco", banco, entrada=Roteiro("1", "10"))
    assert "1. Conta Nubank: R$ 70,00" in linhas
    assert any(l.startswith("LancamentoRegistrado: lançamento 1 (Despesa) de R$ 30,00") for l in linhas)


def test_armazenamento_em_memoria_comeca_sempre_do_zero(tmp_path):
    for _ in range(2):
        linhas = _rodar("--armazenamento", "memoria", "--saida", str(tmp_path), "--formato", "md")
        assert "Banco vazio: cadastrando o cenário de outubro/2026." in linhas
