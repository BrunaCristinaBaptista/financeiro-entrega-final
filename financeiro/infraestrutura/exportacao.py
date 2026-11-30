"""Exportação do relatório em formatos diferentes (Factory Method).

ExportadorRelatorio.gerar() é o método-molde: o roteiro do relatório (título,
resumo, gastos por categoria, conciliação) é o mesmo para todos os formatos.
O que muda é o "documento" que recebe esse conteúdo, e quem decide qual
documento criar é cada subclasse, no factory method criar_documento().
"""
import csv
import io
from abc import ABC, abstractmethod
from html import escape
from pathlib import Path
from typing import Any, List, Sequence

from financeiro.aplicacao.relatorio import RelatorioExtrato

# Tipos de coluna: cada documento decide como mostrar cada tipo.
TEXTO, MOEDA, PERCENTUAL, DATA = "texto", "moeda", "percentual", "data"


class Documento(ABC):
    """O produto do Factory Method: sabe montar o conteúdo em um formato."""

    @property
    @abstractmethod
    def extensao(self) -> str:
        pass

    @abstractmethod
    def adicionar_titulo(self, texto: str) -> None:
        pass

    @abstractmethod
    def adicionar_tabela(self, titulo: str, colunas: Sequence[str],
                         linhas: Sequence[Sequence[Any]], tipos: Sequence[str]) -> None:
        pass

    @abstractmethod
    def conteudo(self) -> str:
        pass

    def _formatar(self, valor: Any, tipo: str) -> str:
        """Formatação para leitura humana (HTML e Markdown). O CSV sobrescreve."""
        if tipo == MOEDA:
            texto = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            return f"- R$ {texto}" if valor < 0 else f"R$ {texto}"
        if tipo == PERCENTUAL:
            return f"{valor:.2f}".replace(".", ",") + "%"
        if tipo == DATA:
            return valor.strftime("%d/%m/%Y")
        return str(valor)


class DocumentoCSV(Documento):
    """CSV para abrir na planilha: separador ';' e vírgula decimal (padrão do Excel em português).

    Valores ficam como números puros (sem "R$"), para a planilha conseguir somar.
    """

    def __init__(self) -> None:
        self._saida = io.StringIO()
        self._escritor = csv.writer(self._saida, delimiter=";", lineterminator="\n")

    @property
    def extensao(self) -> str:
        return "csv"

    def adicionar_titulo(self, texto: str) -> None:
        self._escritor.writerow([texto])
        self._escritor.writerow([])

    def adicionar_tabela(self, titulo, colunas, linhas, tipos) -> None:
        self._escritor.writerow([titulo])
        self._escritor.writerow(colunas)
        for linha in linhas:
            self._escritor.writerow([self._formatar(v, t) for v, t in zip(linha, tipos)])
        self._escritor.writerow([])

    def _formatar(self, valor: Any, tipo: str) -> str:
        if tipo in (MOEDA, PERCENTUAL):
            return f"{valor:.2f}".replace(".", ",")
        return super()._formatar(valor, tipo)

    def conteudo(self) -> str:
        return self._saida.getvalue()


class DocumentoHTML(Documento):
    """Página HTML completa, pronta para abrir no navegador ou imprimir."""

    def __init__(self) -> None:
        self._titulo = "Relatório"
        self._partes: List[str] = []

    @property
    def extensao(self) -> str:
        return "html"

    def adicionar_titulo(self, texto: str) -> None:
        self._titulo = texto
        self._partes.append(f"<h1>{escape(texto)}</h1>")

    def adicionar_tabela(self, titulo, colunas, linhas, tipos) -> None:
        cabecalho = "".join(f"<th>{escape(c)}</th>" for c in colunas)
        if linhas:
            corpo = "".join(
                "<tr>" + "".join(
                    f'<td class="{t}">{escape(self._formatar(v, t))}</td>' for v, t in zip(linha, tipos)
                ) + "</tr>"
                for linha in linhas
            )
        else:
            corpo = f'<tr><td colspan="{len(colunas)}" class="vazio">Nenhum item.</td></tr>'
        self._partes.append(
            f"<h2>{escape(titulo)}</h2>\n<table>\n<thead><tr>{cabecalho}</tr></thead>\n"
            f"<tbody>{corpo}</tbody>\n</table>"
        )

    def conteudo(self) -> str:
        estilo = (
            "body{font-family:sans-serif;max-width:800px;margin:2em auto;color:#263238}"
            "table{border-collapse:collapse;width:100%;margin-bottom:1.5em}"
            "th,td{border:1px solid #CFD8DC;padding:6px 10px;text-align:left}"
            "th{background:#ECEFF1}td.moeda,td.percentual{text-align:right}"
            "td.vazio{color:#78909C;font-style:italic}"
        )
        corpo = "\n".join(self._partes)
        return (
            "<!DOCTYPE html>\n<html lang=\"pt-BR\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{escape(self._titulo)}</title>\n<style>{estilo}</style>\n</head>\n"
            f"<body>\n{corpo}\n</body>\n</html>\n"
        )


class DocumentoMarkdown(Documento):
    """Markdown, para colar num README ou ler direto no GitHub."""

    def __init__(self) -> None:
        self._linhas: List[str] = []

    @property
    def extensao(self) -> str:
        return "md"

    def adicionar_titulo(self, texto: str) -> None:
        self._linhas += [f"# {texto}", ""]

    def adicionar_tabela(self, titulo, colunas, linhas, tipos) -> None:
        self._linhas += [f"## {titulo}", ""]
        if not linhas:
            self._linhas += ["_Nenhum item._", ""]
            return
        alinhamento = ["---:" if t in (MOEDA, PERCENTUAL) else "---" for t in tipos]
        self._linhas.append("| " + " | ".join(colunas) + " |")
        self._linhas.append("| " + " | ".join(alinhamento) + " |")
        for linha in linhas:
            celulas = [self._formatar(v, t).replace("|", "\\|") for v, t in zip(linha, tipos)]
            self._linhas.append("| " + " | ".join(celulas) + " |")
        self._linhas.append("")

    def conteudo(self) -> str:
        return "\n".join(self._linhas).rstrip() + "\n"


class ExportadorRelatorio(ABC):
    """Criador do Factory Method."""

    def gerar(self, relatorio: RelatorioExtrato) -> Documento:
        """Método-molde: o mesmo roteiro para qualquer formato."""
        documento = self.criar_documento()
        fechamento = relatorio.fechamento

        documento.adicionar_titulo(f"Relatório financeiro {fechamento.mes:02d}/{fechamento.ano}")
        documento.adicionar_tabela(
            "Resumo do período",
            ["Indicador", "Valor"],
            [
                ["Receitas", fechamento.total_receitas],
                ["Despesas", fechamento.total_despesas],
                ["Resultado líquido", fechamento.resultado_liquido],
                ["Investimentos aportados", fechamento.total_investimentos_aportados],
            ],
            [TEXTO, MOEDA],
        )
        documento.adicionar_tabela(
            "Gastos por categoria",
            ["Categoria", "Valor", "Percentual"],
            [[nome, dados["valor_total"], dados["percentual"]]
             for nome, dados in sorted(relatorio.gastos_por_categoria().items())],
            [TEXTO, MOEDA, PERCENTUAL],
        )
        if relatorio.conciliacao is not None:
            documento.adicionar_tabela(
                f"Conciliação bancária: {relatorio.conciliacao.status.value}",
                ["Situação", "Quantidade"],
                [
                    ["Conciliados", len(relatorio.conciliacao.conciliados)],
                    ["No extrato, mas não lançados no sistema", len(relatorio.movimentacoes_nao_contabilizadas())],
                    ["Lançados no sistema, mas não encontrados no extrato", len(relatorio.lancamentos_nao_encontrados_no_banco())],
                ],
                [TEXTO, TEXTO],
            )
            documento.adicionar_tabela(
                "No extrato, mas não lançados no sistema",
                ["Data", "Descrição", "Valor"],
                [[i.data, i.descricao_bruta, i.valor] for i in relatorio.movimentacoes_nao_contabilizadas()],
                [DATA, TEXTO, MOEDA],
            )
            documento.adicionar_tabela(
                "Lançados no sistema, mas não encontrados no extrato",
                ["Data", "Descrição", "Valor"],
                [[m.data_movimento_bancario, m.descricao, m.valor if m.sinal == "+" else -m.valor]
                 for m in relatorio.lancamentos_nao_encontrados_no_banco()],
                [DATA, TEXTO, MOEDA],
            )
        return documento

    def exportar(self, relatorio: RelatorioExtrato, pasta: Path, nome: str = "relatorio") -> Path:
        """Gera o documento e grava em <pasta>/<nome>.<extensão do formato>."""
        documento = self.gerar(relatorio)
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        caminho = pasta / f"{nome}.{documento.extensao}"
        caminho.write_text(documento.conteudo(), encoding="utf-8")
        return caminho

    @abstractmethod
    def criar_documento(self) -> Documento:
        """Factory method: cada formato decide qual documento criar."""


class ExportadorCSV(ExportadorRelatorio):
    def criar_documento(self) -> Documento:
        return DocumentoCSV()


class ExportadorHTML(ExportadorRelatorio):
    def criar_documento(self) -> Documento:
        return DocumentoHTML()


class ExportadorMarkdown(ExportadorRelatorio):
    def criar_documento(self) -> Documento:
        return DocumentoMarkdown()
