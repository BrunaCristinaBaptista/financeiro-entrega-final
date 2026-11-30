"""Caso de uso de consulta: a trilha de auditoria."""
from typing import List

from financeiro.aplicacao.portas import RegistroAuditoria


class ListarAuditoria:
    """Devolve as linhas da trilha, da mais antiga para a mais nova."""

    def __init__(self, registro: RegistroAuditoria) -> None:
        self._registro = registro

    def executar(self) -> List[str]:
        return self._registro.entradas()
