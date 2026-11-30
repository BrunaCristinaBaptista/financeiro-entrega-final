"""Testes de arquitetura: verificam a regra de dependência entre as camadas.

Criar as pastas não cria camadas; a regra só vale se for verificada. Estes testes
leem o código-fonte com `ast` (sem importar nada) e conferem quem importa quem.
"""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "financeiro"
MAIN = RAIZ.parent / "main.py"
CAMADAS = {"dominio", "aplicacao", "infraestrutura", "entrada"}


def _imports_de(arquivos) -> list[tuple[str, str]]:
    encontrados = []
    for arquivo in arquivos:
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
                encontrados.append((arquivo.relative_to(RAIZ.parent).as_posix(), no.module))
            elif isinstance(no, ast.Import):
                encontrados += [(arquivo.relative_to(RAIZ.parent).as_posix(), a.name) for a in no.names]
    return encontrados


def _imports(camada: str) -> list[tuple[str, str]]:
    """Pares (arquivo, módulo importado) de todos os arquivos da camada."""
    return _imports_de(sorted((RAIZ / camada).rglob("*.py")))


def _violacoes(camada: str, proibidas: set[str]) -> list[str]:
    """Imports de `camada` que apontam para alguma camada proibida do pacote financeiro."""
    return _violacoes_em(_imports(camada), proibidas)


def _violacoes_em(imports, proibidas: set[str]) -> list[str]:
    violacoes = []
    for arquivo, modulo in imports:
        partes = modulo.split(".")
        if partes[0] == "financeiro" and len(partes) > 1 and partes[1] in proibidas:
            violacoes.append(f"{arquivo} importa {modulo}")
    return violacoes


def test_dominio_nao_conhece_as_outras_camadas() -> None:
    assert _violacoes("dominio", {"aplicacao", "infraestrutura", "composicao", "entrada"}) == []


def test_aplicacao_nao_conhece_a_infraestrutura() -> None:
    assert _violacoes("aplicacao", {"infraestrutura", "composicao", "entrada"}) == []


def test_infraestrutura_nao_conhece_a_raiz_de_composicao() -> None:
    assert _violacoes("infraestrutura", {"composicao", "entrada"}) == []


def test_entrada_nao_conhece_a_infraestrutura() -> None:
    """A entrada pede o sistema montado à raiz de composição; quem conhece as peças concretas é ela."""
    assert _violacoes("entrada", {"infraestrutura"}) == []


def test_nenhuma_camada_interna_importa_a_entrada() -> None:
    for camada in ("dominio", "aplicacao", "infraestrutura"):
        assert _violacoes(camada, {"entrada"}) == [], camada


def test_main_so_conhece_a_composicao_e_a_entrada() -> None:
    assert _violacoes_em(_imports_de([MAIN]), {"dominio", "aplicacao", "infraestrutura"}) == []


def test_dominio_e_aplicacao_nao_falam_com_banco_nem_com_arquivos() -> None:
    """Banco de dados, CSV, JSON e log são detalhes de infraestrutura."""
    proibidos = {"sqlite3", "csv", "json", "logging"}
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
