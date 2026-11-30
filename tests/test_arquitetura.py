"""Testes de arquitetura: verificam a regra de dependência entre as camadas.

Criar as pastas não cria camadas; a regra só vale se for verificada. Estes testes
leem o código-fonte com `ast` (sem importar nada) e conferem quem importa quem.
"""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "financeiro"
CAMADAS = {"dominio", "aplicacao", "infraestrutura"}


def _imports(camada: str) -> list[tuple[str, str]]:
    """Pares (arquivo, módulo importado) de todos os arquivos da camada."""
    encontrados = []
    for arquivo in sorted((RAIZ / camada).rglob("*.py")):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
                encontrados.append((arquivo.relative_to(RAIZ).as_posix(), no.module))
            elif isinstance(no, ast.Import):
                encontrados += [(arquivo.relative_to(RAIZ).as_posix(), a.name) for a in no.names]
    return encontrados


def _violacoes(camada: str, proibidas: set[str]) -> list[str]:
    """Imports de `camada` que apontam para alguma camada proibida do pacote financeiro."""
    violacoes = []
    for arquivo, modulo in _imports(camada):
        partes = modulo.split(".")
        if partes[0] == "financeiro" and len(partes) > 1 and partes[1] in proibidas:
            violacoes.append(f"{arquivo} importa {modulo}")
    return violacoes


def test_dominio_nao_conhece_as_outras_camadas() -> None:
    assert _violacoes("dominio", {"aplicacao", "infraestrutura", "composicao"}) == []


def test_aplicacao_nao_conhece_a_infraestrutura() -> None:
    assert _violacoes("aplicacao", {"infraestrutura", "composicao"}) == []


def test_infraestrutura_nao_conhece_a_raiz_de_composicao() -> None:
    assert _violacoes("infraestrutura", {"composicao"}) == []


def test_dominio_e_aplicacao_nao_falam_com_banco_nem_com_arquivos() -> None:
    """Banco de dados, CSV e JSON são detalhes de infraestrutura."""
    proibidos = {"sqlite3", "csv", "json"}
    encontrados = [
        f"{arquivo} importa {modulo}"
        for camada in ("dominio", "aplicacao")
        for arquivo, modulo in _imports(camada)
        if modulo.split(".")[0] in proibidos
    ]
    assert encontrados == []


def test_nao_ha_modulos_soltos_alem_da_raiz_de_composicao() -> None:
    """Todo arquivo do pacote mora numa camada; só a raiz de composição fica de fora."""
    soltos = {p.name for p in RAIZ.glob("*.py")} - {"__init__.py", "composicao.py"}
    pastas = {p.name for p in RAIZ.iterdir() if p.is_dir() and p.name != "__pycache__"}
    assert soltos == set()
    assert pastas == CAMADAS
