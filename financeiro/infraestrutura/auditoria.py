"""Registros de auditoria: em memória e em SQLite (a trilha sobrevive ao fim do programa).

Persistir a auditoria foi uma decisão: quando uma reação falha, a linha de FALHA
é o único sinal de que algo ficou pela metade. Se ela sumisse ao fechar o
programa, isolar a falha seria o mesmo que escondê-la.
"""
import sqlite3
from datetime import datetime
from typing import Callable, List, Optional

from financeiro.aplicacao.portas import RegistroAuditoria
from financeiro.infraestrutura.repositorios_sqlite import TransacaoSQLite

ESQUEMA_AUDITORIA = """
CREATE TABLE IF NOT EXISTS auditoria (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    momento   TEXT NOT NULL,
    entrada   TEXT NOT NULL
);
"""


class RegistroAuditoriaMemoria(RegistroAuditoria):

    def __init__(self) -> None:
        self._entradas: List[str] = []

    def registrar(self, entrada: str) -> None:
        if not entrada or not entrada.strip():
            raise ValueError("A entrada de auditoria não pode ser vazia.")
        self._entradas.append(entrada)

    def entradas(self) -> List[str]:
        return list(self._entradas)  # cópia: ninguém de fora altera a trilha


class RegistroAuditoriaSQLite(RegistroAuditoria):

    def __init__(self, conexao: sqlite3.Connection, transacao: Optional[TransacaoSQLite] = None,
                 relogio: Callable[[], datetime] = datetime.now) -> None:
        self._conexao = conexao
        self._transacao = transacao or TransacaoSQLite(conexao)
        self._relogio = relogio
        conexao.executescript(ESQUEMA_AUDITORIA)

    def registrar(self, entrada: str) -> None:
        if not entrada or not entrada.strip():
            raise ValueError("A entrada de auditoria não pode ser vazia.")
        with self._transacao:
            self._conexao.execute("INSERT INTO auditoria (momento, entrada) VALUES (?, ?)",
                                  (self._relogio().isoformat(timespec="seconds"), entrada))

    def entradas(self) -> List[str]:
        return [linha[0] for linha in self._conexao.execute("SELECT entrada FROM auditoria ORDER BY id")]
