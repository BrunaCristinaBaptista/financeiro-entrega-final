"""Auditoria (contrato rodando nas duas implementações), transação SQLite e notificador."""
import sqlite3
from datetime import datetime

import pytest

from financeiro.infraestrutura.auditoria import RegistroAuditoriaMemoria, RegistroAuditoriaSQLite
from financeiro.infraestrutura.notificacao import NotificadorTerminal
from financeiro.infraestrutura.repositorios_sqlite import TransacaoSQLite, criar_esquema


def _sqlite():
    return RegistroAuditoriaSQLite(sqlite3.connect(":memory:"))


@pytest.fixture(params=["memoria", "sqlite"])
def registro(request):
    return RegistroAuditoriaMemoria() if request.param == "memoria" else _sqlite()


# ---------- contrato do registro de auditoria ----------

def test_comeca_vazio(registro):
    assert registro.entradas() == []


def test_devolve_as_entradas_na_ordem(registro):
    registro.registrar("primeira")
    registro.registrar("segunda")
    assert registro.entradas() == ["primeira", "segunda"]


def test_alterar_a_lista_devolvida_nao_altera_a_trilha(registro):
    registro.registrar("primeira")
    registro.entradas().append("intrusa")
    assert registro.entradas() == ["primeira"]


@pytest.mark.parametrize("vazia", ["", "   "])
def test_entrada_vazia_e_recusada(registro, vazia):
    with pytest.raises(ValueError, match="vazia"):
        registro.registrar(vazia)


# ---------- só no SQLite ----------

def test_trilha_sobrevive_ao_reinicio_do_programa(tmp_path):
    arquivo = str(tmp_path / "financeiro.db")
    conexao = sqlite3.connect(arquivo)
    RegistroAuditoriaSQLite(conexao).registrar("FALHA: algo deu errado")
    conexao.close()

    conexao_nova = sqlite3.connect(arquivo)
    try:
        assert RegistroAuditoriaSQLite(conexao_nova).entradas() == ["FALHA: algo deu errado"]
    finally:
        conexao_nova.close()


def test_guarda_o_momento_pelo_relogio_injetado():
    conexao = sqlite3.connect(":memory:")
    RegistroAuditoriaSQLite(conexao, relogio=lambda: datetime(2026, 10, 5, 9, 30)).registrar("x")
    assert conexao.execute("SELECT momento FROM auditoria").fetchone() == ("2026-10-05T09:30:00",)


# ---------- TransacaoSQLite ----------

@pytest.fixture
def conexao():
    conexao = sqlite3.connect(":memory:")
    criar_esquema(conexao)
    conexao.execute("CREATE TABLE t (v INTEGER)")
    return conexao


def _valores(conexao):
    return [v for (v,) in conexao.execute("SELECT v FROM t ORDER BY v")]


def test_transacao_confirma_ao_sair_sem_erro(conexao):
    with TransacaoSQLite(conexao):
        conexao.execute("INSERT INTO t VALUES (1)")
    conexao.rollback()  # não desfaz o que já foi confirmado
    assert _valores(conexao) == [1]


def test_transacao_desfaz_tudo_se_uma_excecao_escapar(conexao):
    with pytest.raises(RuntimeError):
        with TransacaoSQLite(conexao):
            conexao.execute("INSERT INTO t VALUES (1)")
            raise RuntimeError("falhou no meio")
    assert _valores(conexao) == []


def test_so_a_transacao_de_fora_confirma(conexao):
    transacao = TransacaoSQLite(conexao)
    with pytest.raises(RuntimeError):
        with transacao:
            with transacao:  # um repositório gravando dentro do caso de uso
                conexao.execute("INSERT INTO t VALUES (1)")
            # o bloco de dentro terminou, mas ainda não houve COMMIT
            conexao.execute("INSERT INTO t VALUES (2)")
            raise RuntimeError("falhou depois da primeira gravação")
    assert _valores(conexao) == []


# ---------- NotificadorTerminal ----------

def test_notificador_terminal_marca_a_mensagem_como_alerta():
    linhas = []
    NotificadorTerminal(linhas.append).notificar("Orçamento estourado")
    assert linhas == ["[ALERTA] Orçamento estourado"]
