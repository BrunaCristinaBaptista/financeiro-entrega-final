from pathlib import Path
import pytest
from financeiro.infraestrutura.leitores import CriadorLeitor, LeitorCSV, LeitorJSON, LeitorOFX

DADOS = Path(__file__).resolve().parents[2] / "dados"


# ---------- CSV ----------

def test_leitor_csv_le_registros_com_os_nomes_do_cabecalho():
    registros = LeitorCSV().ler(DADOS / "extrato_nubank_2026_10.csv")
    assert len(registros) == 9
    assert registros[0] == {
        "Data": "01/10/2026",
        "Valor": "3500.00",
        "Identificador": "6a1f0c2e-01",
        "Descrição": "Transferência recebida - Empresa Exemplo Ltda",
    }


def test_leitor_csv_aceita_ponto_e_virgula(tmp_path):
    arquivo = tmp_path / "extrato.csv"
    arquivo.write_text("Data;Valor\n01/10/2026;10,50\n", encoding="utf-8")
    assert LeitorCSV().ler(arquivo) == [{"Data": "01/10/2026", "Valor": "10,50"}]


def test_leitor_csv_ignora_linhas_em_branco_e_espacos(tmp_path):
    arquivo = tmp_path / "extrato.csv"
    arquivo.write_text("Data , Valor\n 01/10/2026 , 5.00 \n\n,\n", encoding="utf-8")
    assert LeitorCSV().ler(arquivo) == [{"Data": "01/10/2026", "Valor": "5.00"}]


def test_leitor_csv_aceita_arquivo_em_windows_1252(tmp_path):
    arquivo = tmp_path / "extrato.csv"
    arquivo.write_bytes("Descrição,Valor\nFarmácia,1.00\n".encode("cp1252"))
    assert LeitorCSV().ler(arquivo) == [{"Descrição": "Farmácia", "Valor": "1.00"}]


def test_leitor_csv_vazio_devolve_lista_vazia(tmp_path):
    arquivo = tmp_path / "vazio.csv"
    arquivo.write_text("", encoding="utf-8")
    assert LeitorCSV().ler(arquivo) == []


# ---------- JSON ----------

def test_leitor_json_le_os_mesmos_registros_que_o_csv():
    assert LeitorJSON().ler(DADOS / "extrato_nubank_2026_10.json") == \
        LeitorCSV().ler(DADOS / "extrato_nubank_2026_10.csv")


def test_leitor_json_aceita_lista_direta_e_converte_valores_para_texto(tmp_path):
    arquivo = tmp_path / "extrato.json"
    arquivo.write_text('[{"Valor": 10.5, "Data": "01/10/2026"}]', encoding="utf-8")
    assert LeitorJSON().ler(arquivo) == [{"Valor": "10.5", "Data": "01/10/2026"}]


@pytest.mark.parametrize("conteudo", ['{"outra_chave": []}', '"texto"', "[1, 2]", "{quebrado"])
def test_leitor_json_rejeita_estrutura_invalida(tmp_path, conteudo):
    arquivo = tmp_path / "extrato.json"
    arquivo.write_text(conteudo, encoding="utf-8")
    with pytest.raises(ValueError):
        LeitorJSON().ler(arquivo)


# ---------- OFX ----------

def test_leitor_ofx_transforma_cada_transacao_em_um_registro():
    registros = LeitorOFX().ler(DADOS / "extrato_bb_2026_10.ofx")
    assert len(registros) == 3
    assert registros[1]["FITID"] == "20261010001"
    assert registros[1]["TRNAMT"] == "-150.00"
    assert registros[1]["DTPOSTED"] == "20261010120000[-3:BRT]"
    assert registros[1]["MEMO"] == "PAGTO CONTA AGUA"


def test_leitor_ofx_rejeita_arquivo_que_nao_e_ofx(tmp_path):
    arquivo = tmp_path / "extrato.ofx"
    arquivo.write_text("Data,Valor\n", encoding="utf-8")
    with pytest.raises(ValueError, match="não parece ser um arquivo OFX"):
        LeitorOFX().ler(arquivo)


# ---------- Simple Factory ----------

@pytest.mark.parametrize("nome, classe", [
    ("extrato.csv", LeitorCSV),
    ("EXTRATO.CSV", LeitorCSV),
    ("extrato.json", LeitorJSON),
    ("extrato.ofx", LeitorOFX),
])
def test_criador_escolhe_o_leitor_pela_extensao(nome, classe):
    assert isinstance(CriadorLeitor().criar_para(Path(nome)), classe)


@pytest.mark.parametrize("nome", ["extrato.xlsx", "extrato"])
def test_criador_rejeita_formato_desconhecido(nome):
    with pytest.raises(ValueError, match="Formato de extrato não suportado"):
        CriadorLeitor().criar_para(Path(nome))
