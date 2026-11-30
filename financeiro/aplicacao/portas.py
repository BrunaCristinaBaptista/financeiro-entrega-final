"""Portas de saída: o que a aplicação precisa do mundo externo, descrito por ela.

A abstração pertence a quem a usa (DIP). Os casos de uso dependem só destes
contratos; as classes concretas (LeitorCSV, ImportadorNubank, ExportadorHTML...)
moram na infraestrutura e dependem daqui, nunca o contrário.

- Leitor e Importador são ABC: a infraestrutura herda deles explicitamente,
  porque cada implementação é, de fato, "um leitor" ou "um importador".
- As fábricas e o exportador são Protocol: a aplicação só descreve o formato
  que exige (um método `criar_para`, `criar` ou `exportar`), sem obrigar
  ninguém a herdar de nada. Um dublê de teste serve sem herança.
- Transacao, BarramentoEventos, RegistroAuditoria e Notificador (entrega final)
  são ABC: cada um tem mais de uma implementação de verdade na infraestrutura.
"""
from abc import ABC, abstractmethod
from pathlib import Path
from types import TracebackType
from typing import Any, Callable, Dict, List, Optional, Protocol, Type

from financeiro.aplicacao.relatorio import RelatorioExtrato
from financeiro.dominio.extrato import Banco, ItemExtrato

# Um registro lido do arquivo, com os nomes de campo do próprio arquivo.
Registro = Dict[str, str]


class Leitor(ABC):
    """Entende UM formato de arquivo e devolve os registros como texto."""

    @property
    @abstractmethod
    def formato(self) -> str:
        pass

    @abstractmethod
    def ler(self, caminho: Path) -> List[Registro]:
        pass


class FabricaLeitor(Protocol):
    """O que a aplicação exige de quem escolhe o leitor de um arquivo."""

    def criar_para(self, caminho: Path) -> Leitor:
        ...


class Importador(ABC):
    """Entende o layout de UM banco e transforma registros em itens do extrato."""

    @property
    @abstractmethod
    def banco(self) -> Banco:
        pass

    @abstractmethod
    def importar(self, registros: List[Registro]) -> List[ItemExtrato]:
        pass


class FabricaImportador(Protocol):
    """O que a aplicação exige de quem escolhe o importador de um banco."""

    def criar(self, banco: Banco) -> Importador:
        ...


class Exportador(Protocol):
    """O que a aplicação exige de quem grava o relatório num formato."""

    def exportar(self, relatorio: RelatorioExtrato, pasta: Path, nome: str = "relatorio") -> Path:
        ...



# =====================================================================
# Entrega final: transação, eventos, auditoria e notificação
# =====================================================================

class Transacao(ABC):
    """Agrupa várias gravações num tudo-ou-nada: `with transacao: ...`.

    Pode ser aninhada: só o bloco mais de fora confirma (ou desfaz) de verdade.
    É o que deixa "guardar o lançamento" e "guardar o novo saldo" atômicos,
    mesmo sendo dois repositórios diferentes.
    """

    @abstractmethod
    def __enter__(self) -> "Transacao":
        ...

    @abstractmethod
    def __exit__(self, tipo: Optional[Type[BaseException]], erro: Optional[BaseException],
                 rastro: Optional[TracebackType]) -> None:
        ...


# Um manipulador é qualquer coisa que se chame com o evento: função ou objeto com __call__.
Manipulador = Callable[[Any], None]


class BarramentoEventos(ABC):
    """Por onde a aplicação anuncia fatos e por onde quem se interessa se inscreve.

    Quem publica não sabe quem vai reagir; quem reage não sabe quem publicou.
    """

    @abstractmethod
    def inscrever(self, tipo_evento: type, manipulador: Manipulador) -> None:
        ...

    @abstractmethod
    def publicar(self, evento: object) -> None:
        ...


class RegistroAuditoria(ABC):
    """Onde fica a trilha do que aconteceu no sistema (inclusive as reações que falharam)."""

    @abstractmethod
    def registrar(self, entrada: str) -> None:
        ...

    @abstractmethod
    def entradas(self) -> List[str]:
        ...


class Notificador(ABC):
    """Por onde a pessoa é avisada de algo (terminal hoje; e-mail ou push amanhã)."""

    @abstractmethod
    def notificar(self, mensagem: str) -> None:
        ...
