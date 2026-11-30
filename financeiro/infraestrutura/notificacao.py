"""Notificador que escreve no terminal. Um de e-mail ou push encaixaria na mesma porta."""
from typing import Callable

from financeiro.aplicacao.portas import Notificador


class NotificadorTerminal(Notificador):

    def __init__(self, escrever: Callable[[str], None] = print) -> None:
        self._escrever = escrever

    def notificar(self, mensagem: str) -> None:
        self._escrever(f"[ALERTA] {mensagem}")
