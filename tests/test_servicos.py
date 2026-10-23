from datetime import date
from decimal import Decimal
from pathlib import Path
import pytest
from financeiro.app import executar_demonstracao, montar_aplicacao
from financeiro.categoria import Categoria
from financeiro.conciliador import ResultadoConciliacao, StatusConciliacao
from financeiro.conta import ContaBancaria
from financeiro.exportacao import ExportadorRelatorio
from financeiro.fechamento import Fechamento
from financeiro.forma_pagamento import Pix
from financeiro.importacao.importadores import Banco, CriadorImportador
from financeiro.importacao.leitores import CriadorLeitor, Leitor
from financeiro.lancamento import Despesa, Receita
from financeiro.servicos import ServicoImportacao

DADOS = Path(__file__).resolve().parent.parent / "dados"


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


# ---------- dublês ----------

class LeitorFake(Leitor):
    """Devolve registros fixos, sem abrir arquivo nenhum."""

    formato = "FAKE"

    def __init__(self, registros):
        self.registros = registros
        self.caminhos_lidos = []

    def ler(self, caminho):
        self.caminhos_lidos.append(caminho)
        return self.registros


class CriadorLeitorFake:
    def __init__(self, leitor):
        self.leitor = leitor

    def criar_para(self, caminho):
        return self.leitor


class ExportadorEspiao(ExportadorRelatorio):
    """Não grava nada: só registra o que recebeu."""

    def __init__(self):
        self.relatorios = []

    def criar_documento(self):
        raise AssertionError("o espião não deveria criar documentos")

    def exportar(self, relatorio, pasta, nome="relatorio"):
        self.relatorios.append((relatorio, nome))
        return Path(pasta) / f"{nome}.espiao"


def servico_com(leitor=None, exportador=None):
    criador_leitor = CriadorLeitorFake(leitor) if leitor else CriadorLeitor()
    return ServicoImportacao(criador_leitor, CriadorImportador(), exportador or ExportadorEspiao())


REGISTROS_NUBANK = [
    {"Data": "01/10/2026", "Valor": "1000.00", "Identificador": "a", "Descrição": "SALARIO"},
    {"Data": "02/10/2026", "Valor": "-50.00", "Identificador": "b", "Descrição": "MERCADO"},
]


# ---------- importação com colaboradores reais ----------

@pytest.mark.parametrize("arquivo, banco, quantidade", [
    ("extrato_nubank_2026_10.csv", Banco.NUBANK, 9),
    ("extrato_nubank_2026_10.json", Banco.NUBANK, 9),
    ("extrato_bb_2026_10.ofx", Banco.BANCO_DO_BRASIL, 3),
])
def test_importa_extrato_escolhendo_leitor_pelo_arquivo_e_importador_pelo_banco(arquivo, banco, quantidade):
    itens = montar_aplicacao().importar_extrato(DADOS / arquivo, banco)
    assert len(itens) == quantidade


# ---------- trocando colaboradores por dublês, sem editar o serviço ----------

def test_leitor_fake_dispensa_arquivo_de_verdade():
    leitor = LeitorFake(REGISTROS_NUBANK)
    itens = servico_com(leitor=leitor).importar_extrato(Path("nao/existe.csv"), Banco.NUBANK)
    assert [i.valor for i in itens] == [Decimal("1000.00"), Decimal("-50.00")]
    assert leitor.caminhos_lidos == [Path("nao/existe.csv")]


def test_conciliar_usa_o_extrato_lido_pelo_leitor_injetado():
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=100.0)
    cat = Categoria.criar_ou_obter("Geral")
    lancamentos = [
        Receita(1000, date(2026, 10, 1), conta, cat),
        Despesa(50, date(2026, 10, 2), conta, Pix(), cat),
    ]
    resultado = servico_com(leitor=LeitorFake(REGISTROS_NUBANK)).conciliar(
        Path("qualquer.csv"), Banco.NUBANK, conta, lancamentos)
    assert resultado.status is StatusConciliacao.CONCILIADO


def test_processar_mes_entrega_ao_exportador_o_relatorio_do_mes():
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=100.0)
    cat = Categoria.criar_ou_obter("Geral")
    fechamento = Fechamento(mes=10, ano=2026)
    fechamento.adicionar_lancamento(Receita(1000, date(2026, 10, 1), conta, cat))
    espiao = ExportadorEspiao()

    caminho = servico_com(leitor=LeitorFake(REGISTROS_NUBANK), exportador=espiao).processar_mes(
        Path("qualquer.csv"), Banco.NUBANK, conta, fechamento, Path("saida"))

    [(relatorio, nome)] = espiao.relatorios
    assert nome == "relatorio_2026_10"
    assert caminho == Path("saida/relatorio_2026_10.espiao")
    assert relatorio.fechamento is fechamento
    # o débito de 50 do extrato não foi lançado no sistema
    assert [i.id_transacao for i in relatorio.movimentacoes_nao_contabilizadas()] == ["b"]


def test_erro_do_importador_chega_ao_chamador_com_a_mensagem_original():
    leitor = LeitorFake([{"Data": "01/10/2026"}])
    with pytest.raises(ValueError, match="faltam os campos"):
        servico_com(leitor=leitor).importar_extrato(Path("x.csv"), Banco.NUBANK)


# ---------- raiz de composição ----------

@pytest.mark.parametrize("formato", ["csv", "html", "md"])
def test_raiz_de_composicao_monta_o_servico_com_o_exportador_escolhido(formato, tmp_path):
    caminho = montar_aplicacao(formato).gerar_relatorio(
        Fechamento(mes=10, ano=2026), ResultadoConciliacao(), tmp_path, "teste")
    assert caminho == tmp_path / f"teste.{formato}"
    assert caminho.exists()


def test_raiz_de_composicao_rejeita_formato_desconhecido():
    with pytest.raises(ValueError, match="Formato de relatório desconhecido"):
        montar_aplicacao("pdf")


def test_demonstracao_gera_o_relatorio_de_outubro(tmp_path):
    caminho = executar_demonstracao(tmp_path, "md")
    conteudo = caminho.read_text(encoding="utf-8")
    assert caminho.name == "relatorio_2026_10.md"
    assert "| Conciliados | 7 |" in conteudo
    assert "Tarifa de serviço" in conteudo
    assert "Venda que o cliente ainda não pagou" in conteudo
