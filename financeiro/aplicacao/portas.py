"""Portas de saída: o que a aplicação precisa do mundo externo, descrito por ela.

A abstração pertence a quem a usa (DIP). Os casos de uso dependem só destes
contratos; as classes concretas (LeitorCSV, ImportadorNubank, ExportadorHTML...)
moram na infraestrutura e dependem daqui, nunca o contrário.

- Leitor e Importador são ABC: a infraestrutura herda deles explicitamente,
  porque cada implementação é, de fato, "um leitor" ou "um importador".
- As fábricas e o exportador são Protocol: a aplicação só descreve o formato
  que exige (um método `criar_para`, `criar` ou `exportar`), sem obrigar
  ninguém a herdar de nada. Um dublê de teste serve sem herança.
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Protocol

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

