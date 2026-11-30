from datetime import date
from decimal import Decimal
from pathlib import Path
import pytest
from financeiro.dominio.extrato import Banco
from financeiro.infraestrutura.importadores import (
    CriadorImportador,
    ImportadorBancoDoBrasil,
    ImportadorNubank,
)
from financeiro.infraestrutura.leitores import LeitorCSV, LeitorJSON, LeitorOFX

DADOS = Path(__file__).resolve().parents[2] / "dados"


def registro_nubank(**alteracoes):
    registro = {"Data": "12/10/2026", "Valor": "-45.00", "Identificador": "abc-1",
                "Descrição": "Pix - Farmácia"}
    registro.update(alteracoes)
    return registro


# ---------- Nubank ----------

def test_nubank_converte_data_valor_identificador_e_descricao():
    [item] = ImportadorNubank().importar([registro_nubank()])
    assert item.id_transacao == "abc-1"
    assert item.data == date(2026, 10, 12)
    assert item.valor == Decimal("-45.00")
    assert item.descricao_bruta == "Pix - Farmácia"


def test_nubank_importa_o_extrato_csv_de_exemplo():
    itens = ImportadorNubank().importar(LeitorCSV().ler(DADOS / "extrato_nubank_2026_10.csv"))
    assert len(itens) == 9
    assert sum(i.valor for i in itens) == Decimal("1266.90")


def test_nubank_csv_e_json_geram_os_mesmos_itens():
    importador = ImportadorNubank()
    pelo_csv = importador.importar(LeitorCSV().ler(DADOS / "extrato_nubank_2026_10.csv"))
    pelo_json = importador.importar(LeitorJSON().ler(DADOS / "extrato_nubank_2026_10.json"))
    assert pelo_csv == pelo_json


def test_nubank_campo_faltando_indica_o_registro_e_o_campo():
    registro = registro_nubank()
    del registro["Identificador"]
    with pytest.raises(ValueError, match="registro 1: faltam os campos Identificador"):
        ImportadorNubank().importar([registro])


@pytest.mark.parametrize("alteracao", [{"Data": "2026-10-12"}, {"Valor": "R$ 45"}, {"Valor": "0.00"}])
def test_nubank_dado_invalido_gera_erro_claro(alteracao):
    with pytest.raises(ValueError, match="dado inválido"):
        ImportadorNubank().importar([registro_nubank(**alteracao)])


# ---------- Banco do Brasil ----------

def test_banco_do_brasil_importa_o_extrato_ofx_de_exemplo():
    itens = ImportadorBancoDoBrasil().importar(LeitorOFX().ler(DADOS / "extrato_bb_2026_10.ofx"))
    assert [i.id_transacao for i in itens] == ["20261005001", "20261010001", "20261020001"]
    assert itens[0].data == date(2026, 10, 5)
    assert itens[0].valor == Decimal("2000.00")
    assert itens[2].valor == Decimal("-35.50")
    assert itens[1].descricao_bruta == "PAGTO CONTA AGUA"


def test_banco_do_brasil_usa_name_quando_nao_ha_memo():
    [item] = ImportadorBancoDoBrasil().importar(
        [{"DTPOSTED": "20261001", "TRNAMT": "10.00", "FITID": "1", "NAME": "DEPOSITO"}])
    assert item.descricao_bruta == "DEPOSITO"


def test_extrato_de_um_banco_no_importador_de_outro_e_recusado():
    registros_nubank = LeitorCSV().ler(DADOS / "extrato_nubank_2026_10.csv")
    with pytest.raises(ValueError, match="O arquivo é mesmo deste banco"):
        ImportadorBancoDoBrasil().importar(registros_nubank)


# ---------- Simple Factory ----------

@pytest.mark.parametrize("banco, classe", [
    (Banco.NUBANK, ImportadorNubank),
    (Banco.BANCO_DO_BRASIL, ImportadorBancoDoBrasil),
])
def test_criador_escolhe_o_importador_pelo_banco(banco, classe):
    importador = CriadorImportador().criar(banco)
    assert isinstance(importador, classe)
    assert importador.banco is banco


def test_criador_exige_o_enum_banco():
    with pytest.raises(TypeError):
        CriadorImportador().criar("Nubank")
