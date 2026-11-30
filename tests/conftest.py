import pytest

from financeiro.dominio.categoria import Categoria


@pytest.fixture(autouse=True)
def _categorias_limpas():
    """As categorias ficam num cadastro da classe: cada teste começa sem nenhuma."""
    Categoria.limpar_cadastros()
    yield
    Categoria.limpar_cadastros()
