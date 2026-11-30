import csv
import io
from datetime import date
import pytest
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conciliador import ConciliadorBancario
from financeiro.dominio.extrato import ItemExtrato
from financeiro.dominio.conta import ContaBancaria
from financeiro.infraestrutura.exportacao import (
    Documento,
    DocumentoCSV,
    DocumentoHTML,
    DocumentoMarkdown,
    ExportadorCSV,
    ExportadorHTML,
    ExportadorMarkdown,
    ExportadorRelatorio,
)
from financeiro.dominio.fechamento import Fechamento
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.lancamento import Despesa, Receita
from financeiro.aplicacao.relatorio import RelatorioExtrato


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture
def relatorio():
    conta = ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=5000.0)
    salario = Receita(3500.0, date(2026, 10, 1), conta, Categoria.criar_ou_obter("Salário"))
    aluguel = Despesa(1200.0, date(2026, 10, 3), conta, Pix(), Categoria.criar_ou_obter("Moradia"))
    mercado = Despesa(300.0, date(2026, 10, 8), conta, Pix(), Categoria.criar_ou_obter("Alimentação <casa>"))
    venda = Receita(200.0, date(2026, 10, 30), conta, Categoria.criar_ou_obter("Vendas"))

    fechamento = Fechamento(mes=10, ano=2026)
    for lancamento in (salario, aluguel, mercado, venda):
        fechamento.adicionar_lancamento(lancamento)

    conciliador = ConciliadorBancario(conta)
    conciliador.sincronizar_lancamentos([salario, aluguel, mercado, venda])
    conciliador.carregar_extrato([
        ItemExtrato("1", date(2026, 10, 1), 3500, "SALARIO"),
        ItemExtrato("2", date(2026, 10, 3), -1200, "ALUGUEL"),
        ItemExtrato("3", date(2026, 10, 8), -300, "MERCADO"),
        ItemExtrato("4", date(2026, 10, 28), -12.90, "TARIFA"),
    ])
    return RelatorioExtrato(fechamento, conciliador.conciliar())


# ---------- Factory Method: cada exportador cria o seu documento ----------

@pytest.mark.parametrize("exportador, documento, extensao", [
    (ExportadorCSV(), DocumentoCSV, "csv"),
    (ExportadorHTML(), DocumentoHTML, "html"),
    (ExportadorMarkdown(), DocumentoMarkdown, "md"),
])
def test_cada_exportador_cria_o_documento_do_seu_formato(exportador, documento, extensao):
    criado = exportador.criar_documento()
    assert isinstance(criado, documento)
    assert criado.extensao == extensao


def test_roteiro_do_relatorio_e_o_mesmo_para_qualquer_formato(relatorio):
    """O método-molde chama o documento sempre na mesma ordem; um exportador novo
    só precisa dizer qual documento criar."""

    class DocumentoEspiao(Documento):
        def __init__(self):
            self.chamadas = []

        extensao = "espiao"

        def adicionar_titulo(self, texto):
            self.chamadas.append(("titulo", texto))

        def adicionar_tabela(self, titulo, colunas, linhas, tipos):
            self.chamadas.append(("tabela", titulo))

        def conteudo(self):
            return ""

    class ExportadorEspiao(ExportadorRelatorio):
        def criar_documento(self):
            return DocumentoEspiao()

    documento = ExportadorEspiao().gerar(relatorio)
    assert documento.chamadas == [
        ("titulo", "Relatório financeiro 10/2026"),
        ("tabela", "Resumo do período"),
        ("tabela", "Gastos por categoria"),
        ("tabela", "Conciliação bancária: Pendente"),
        ("tabela", "No extrato, mas não lançados no sistema"),
        ("tabela", "Lançados no sistema, mas não encontrados no extrato"),
    ]


def test_sem_conciliacao_as_tabelas_de_conciliacao_nao_aparecem(relatorio):
    sem_conciliacao = RelatorioExtrato(relatorio.fechamento)
    conteudo = ExportadorMarkdown().gerar(sem_conciliacao).conteudo()
    assert "Conciliação" not in conteudo


# ---------- conteúdo de cada formato ----------

def test_csv_usa_ponto_e_virgula_e_numeros_sem_simbolo_de_moeda(relatorio):
    conteudo = ExportadorCSV().gerar(relatorio).conteudo()
    linhas = list(csv.reader(io.StringIO(conteudo), delimiter=";"))
    assert ["Receitas", "3700,00"] in linhas
    assert ["Despesas", "1500,00"] in linhas
    assert ["Moradia", "1200,00", "80,00"] in linhas
    assert ["28/10/2026", "TARIFA", "-12,90"] in linhas
    assert "R$" not in conteudo


def test_html_e_uma_pagina_completa_com_valores_formatados(relatorio):
    conteudo = ExportadorHTML().gerar(relatorio).conteudo()
    assert conteudo.startswith("<!DOCTYPE html>")
    assert "<title>Relatório financeiro 10/2026</title>" in conteudo
    assert "R$ 3.700,00" in conteudo
    assert "- R$ 12,90" in conteudo
    assert "80,00%" in conteudo


def test_html_escapa_caracteres_especiais(relatorio):
    conteudo = ExportadorHTML().gerar(relatorio).conteudo()
    assert "Alimentação &lt;casa&gt;" in conteudo
    assert "<casa>" not in conteudo


def test_markdown_gera_tabelas_com_valores_alinhados_a_direita(relatorio):
    conteudo = ExportadorMarkdown().gerar(relatorio).conteudo()
    assert conteudo.startswith("# Relatório financeiro 10/2026")
    assert "| Indicador | Valor |" in conteudo
    assert "| --- | ---: |" in conteudo
    assert "| 30/10/2026 | Vendas | R$ 200,00 |" in conteudo


def test_tabela_vazia_e_indicada_em_vez_de_sumir(relatorio):
    sem_pendencias = RelatorioExtrato(relatorio.fechamento, relatorio.conciliacao)
    sem_pendencias.conciliacao.pendentes_no_extrato.clear()
    assert "_Nenhum item._" in ExportadorMarkdown().gerar(sem_pendencias).conteudo()
    assert "Nenhum item." in ExportadorHTML().gerar(sem_pendencias).conteudo()


# ---------- gravação do arquivo ----------

@pytest.mark.parametrize("exportador, extensao", [
    (ExportadorCSV(), "csv"), (ExportadorHTML(), "html"), (ExportadorMarkdown(), "md"),
])
def test_exportar_grava_o_arquivo_com_a_extensao_do_formato(relatorio, tmp_path, exportador, extensao):
    caminho = exportador.exportar(relatorio, tmp_path / "saida", nome="outubro")
    assert caminho == tmp_path / "saida" / f"outubro.{extensao}"
    assert caminho.read_text(encoding="utf-8") == exportador.gerar(relatorio).conteudo()
