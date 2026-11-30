import sqlite3
from dataclasses import dataclass

import pytest

from financeiro.aplicacao.portas import Transacao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.repositorios import RepositorioConta, RepositorioLancamento
from financeiro.infraestrutura.repositorios_memoria import (
    RepositorioContaMemoria,
    RepositorioLancamentoMemoria,
    TransacaoMemoria,
)
from financeiro.infraestrutura.repositorios_sqlite import (
    RepositorioContaSQLite,
    RepositorioLancamentoSQLite,
    TransacaoSQLite,
    criar_esquema,
)


@dataclass
class Repositorios:
    contas: RepositorioConta
    lancamentos: RepositorioLancamento
    transacao: Transacao


def abrir_sqlite(caminho: str = ":memory:") -> tuple[Repositorios, sqlite3.Connection]:
    conexao = sqlite3.connect(caminho)
    criar_esquema(conexao)
    transacao = TransacaoSQLite(conexao)
    contas = RepositorioContaSQLite(conexao, transacao)
    return Repositorios(contas, RepositorioLancamentoSQLite(conexao, contas, transacao), transacao), conexao


def montar_repositorios(tipo: str) -> Repositorios:
    if tipo == "memoria":
        return Repositorios(RepositorioContaMemoria(), RepositorioLancamentoMemoria(), TransacaoMemoria())
    if tipo == "sqlite":
        return abrir_sqlite()[0]
    raise ValueError(f"Implementação desconhecida: {tipo}")


IMPLEMENTACOES = ["memoria", "sqlite"]


@pytest.fixture(params=IMPLEMENTACOES)
def repos(request: pytest.FixtureRequest) -> Repositorios:
    """Um único contrato, várias implementações: os testes rodam em todas."""
    return montar_repositorios(request.param)


@pytest.fixture(autouse=True)
def limpar_categorias():
    Categoria.limpar_cadastros()
