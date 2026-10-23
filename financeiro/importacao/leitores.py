"""Leitores de extrato: cada um entende UM formato de arquivo.

O leitor só sabe interpretar a estrutura do arquivo (CSV, OFX, JSON) e devolve
os registros como dicionários de texto, com os nomes de campo do próprio arquivo.
Ele não sabe nada de banco: o que cada campo significa é trabalho do importador.
"""
import csv
import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List

Registro = Dict[str, str]


def _ler_texto(caminho: Path) -> str:
    """Lê o arquivo como UTF-8; extratos de bancos brasileiros às vezes vêm em Windows-1252."""
    dados = Path(caminho).read_bytes()
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252")


class Leitor(ABC):
    """Contrato: recebe o caminho de um arquivo e devolve a lista de registros."""

    @property
    @abstractmethod
    def formato(self) -> str:
        pass

    @abstractmethod
    def ler(self, caminho: Path) -> List[Registro]:
        pass


class LeitorCSV(Leitor):
    """CSV com cabeçalho. Descobre sozinho se o separador é vírgula ou ponto e vírgula."""

    @property
    def formato(self) -> str:
        return "CSV"

    def ler(self, caminho: Path) -> List[Registro]:
        texto = _ler_texto(caminho)
        if not texto.strip():
            return []
        try:
            dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=",;")
        except csv.Error:
            raise ValueError(f"Não foi possível identificar o separador do CSV '{caminho}'.")
        linhas = csv.DictReader(texto.splitlines(), dialect=dialeto)
        return [
            {chave.strip(): (valor or "").strip() for chave, valor in linha.items() if chave}
            for linha in linhas
            if any((valor or "").strip() for valor in linha.values())
        ]


class LeitorJSON(Leitor):
    """JSON no formato de resposta de API: uma lista de objetos, ou {"transacoes": [...]}."""

    @property
    def formato(self) -> str:
        return "JSON"

    def ler(self, caminho: Path) -> List[Registro]:
        try:
            conteudo = json.loads(_ler_texto(caminho))
        except json.JSONDecodeError as erro:
            raise ValueError(f"JSON inválido em '{caminho}': {erro.msg}.") from erro
        if isinstance(conteudo, dict):
            conteudo = conteudo.get("transacoes")
        if not isinstance(conteudo, list) or not all(isinstance(item, dict) for item in conteudo):
            raise ValueError(f"'{caminho}' deve conter uma lista de transações.")
        return [{str(chave): str(valor).strip() for chave, valor in item.items()} for item in conteudo]


class LeitorOFX(Leitor):
    """OFX (formato padrão de extrato bancário). Cada <STMTTRN> vira um registro.

    O OFX 1.x é parecido com XML, mas as tags de valor não são fechadas
    (ex.: <TRNAMT>-50.00), por isso a leitura é feita com expressões regulares.
    """

    _TRANSACAO = re.compile(r"<STMTTRN>(.*?)</STMTTRN>", re.S | re.I)
    _CAMPO = re.compile(r"<(\w+)>([^<\r\n]*)")

    @property
    def formato(self) -> str:
        return "OFX"

    def ler(self, caminho: Path) -> List[Registro]:
        texto = _ler_texto(caminho)
        if "<OFX>" not in texto.upper():
            raise ValueError(f"'{caminho}' não parece ser um arquivo OFX.")
        registros = []
        for bloco in self._TRANSACAO.findall(texto):
            campos = {tag.upper(): valor.strip() for tag, valor in self._CAMPO.findall(bloco)}
            registros.append(campos)
        return registros


class CriadorLeitor:
    """Simple Factory: escolhe o leitor pela extensão do arquivo.

    A decisão é um dado simples (a extensão), por isso basta uma factory
    com um único ponto de decisão, em vez de uma hierarquia de criadores.
    """

    def __init__(self) -> None:
        self._leitores = {".csv": LeitorCSV, ".json": LeitorJSON, ".ofx": LeitorOFX}

    @property
    def extensoes_suportadas(self) -> List[str]:
        return sorted(self._leitores)

    def criar_para(self, caminho: Path) -> Leitor:
        extensao = Path(caminho).suffix.lower()
        classe = self._leitores.get(extensao)
        if classe is None:
            raise ValueError(
                f"Formato de extrato não suportado: '{extensao or 'sem extensão'}'. "
                f"Use um destes: {', '.join(self.extensoes_suportadas)}."
            )
        return classe()
