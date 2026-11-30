"""Barramento de eventos em memória: o adaptador da porta BarramentoEventos."""
from typing import Callable, Dict, List, Optional

from financeiro.aplicacao.portas import BarramentoEventos, Manipulador

AoFalhar = Callable[[object, Manipulador, Exception], None]


class BarramentoEmMemoria(BarramentoEventos):
    """Entrega cada evento, na hora e no mesmo processo, a quem se inscreveu no seu tipo.

    - Síncrono: `publicar` só volta depois de todos os manipuladores terminarem.
    - Assinatura pelo TIPO EXATO do evento, na ordem de inscrição.
    - Sem `ao_falhar`, o erro de um manipulador sobe para quem publicou e os
      seguintes não rodam (propagar). Com `ao_falhar`, o erro vai para essa
      função e os seguintes continuam (isolar). Quem escolhe é a raiz de composição.
    """

    def __init__(self, ao_falhar: Optional[AoFalhar] = None) -> None:
        self._manipuladores: Dict[type, List[Manipulador]] = {}
        self._ao_falhar = ao_falhar

    def inscrever(self, tipo_evento: type, manipulador: Manipulador) -> None:
        self._manipuladores.setdefault(tipo_evento, []).append(manipulador)

    def publicar(self, evento: object) -> None:
        for manipulador in list(self._manipuladores.get(type(evento), [])):
            try:
                manipulador(evento)
            except Exception as erro:
                if self._ao_falhar is None:
                    raise
                self._ao_falhar(evento, manipulador, erro)
