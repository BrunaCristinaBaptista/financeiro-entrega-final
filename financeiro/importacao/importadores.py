"""Importadores de extrato: cada um entende o jeito de UM banco escrever o extrato.

O leitor já transformou o arquivo em registros (dicionários de texto). O
importador sabe o que cada campo significa naquele banco: qual campo é a data,
em que formato ela vem, como o valor e o sinal são escritos e qual campo
identifica a transação. O resultado é sempre uma lista de ItemExtrato.
"""
from abc import ABC, abstractmethod
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Dict, List, Tuple

from financeiro.conciliador import ItemExtrato

Registro = Dict[str, str]


class Banco(Enum):
    NUBANK = "Nubank"
    BANCO_DO_BRASIL = "Banco do Brasil"


class Importador(ABC):
    """Base dos importadores. importar() é o método-molde: o fluxo é igual para
    todos os bancos (validar campos, converter cada registro, montar o item);
    cada subclasse responde apenas como ler data, valor, identificador e descrição.
    """

    @property
    @abstractmethod
    def banco(self) -> Banco:
        pass

    @property
    @abstractmethod
    def campos_obrigatorios(self) -> Tuple[str, ...]:
        pass

    def importar(self, registros: List[Registro]) -> List[ItemExtrato]:
        itens = []
        for numero, registro in enumerate(registros, start=1):
            faltando = [c for c in self.campos_obrigatorios if not registro.get(c, "").strip()]
            if faltando:
                raise ValueError(
                    f"Extrato do {self.banco.value}, registro {numero}: faltam os campos "
                    f"{', '.join(faltando)}. O arquivo é mesmo deste banco?"
                )
            try:
                itens.append(ItemExtrato(
                    id_transacao=self._identificador(registro),
                    data=self._data(registro),
                    valor=self._valor(registro),
                    descricao_bruta=self._descricao(registro),
                ))
            except (ValueError, InvalidOperation) as erro:
                raise ValueError(
                    f"Extrato do {self.banco.value}, registro {numero}: dado inválido ({erro})."
                ) from erro
        return itens

    @abstractmethod
    def _data(self, registro: Registro) -> date:
        pass

    @abstractmethod
    def _valor(self, registro: Registro) -> Decimal:
        pass

    @abstractmethod
    def _identificador(self, registro: Registro) -> str:
        pass

    @abstractmethod
    def _descricao(self, registro: Registro) -> str:
        pass


class ImportadorNubank(Importador):
    """Nubank (conta): campos Data, Valor, Identificador e Descrição.

    Data no formato dd/mm/aaaa; valor com ponto decimal e sinal negativo nas saídas.
    O mesmo layout vale para o CSV e para o JSON da API.
    """

    @property
    def banco(self) -> Banco:
        return Banco.NUBANK

    @property
    def campos_obrigatorios(self) -> Tuple[str, ...]:
        return ("Data", "Valor", "Identificador", "Descrição")

    def _data(self, registro: Registro) -> date:
        return datetime.strptime(registro["Data"], "%d/%m/%Y").date()

    def _valor(self, registro: Registro) -> Decimal:
        return Decimal(registro["Valor"])

    def _identificador(self, registro: Registro) -> str:
        return registro["Identificador"]

    def _descricao(self, registro: Registro) -> str:
        return registro["Descrição"]


class ImportadorBancoDoBrasil(Importador):
    """Banco do Brasil: extrato em OFX, com os campos padrão DTPOSTED, TRNAMT, FITID e MEMO.

    A data vem como aaaammdd seguida de hora e fuso (ex.: 20261005120000[-3:BRT]);
    só os 8 primeiros dígitos interessam.
    """

    @property
    def banco(self) -> Banco:
        return Banco.BANCO_DO_BRASIL

    @property
    def campos_obrigatorios(self) -> Tuple[str, ...]:
        return ("DTPOSTED", "TRNAMT", "FITID")

    def _data(self, registro: Registro) -> date:
        return datetime.strptime(registro["DTPOSTED"][:8], "%Y%m%d").date()

    def _valor(self, registro: Registro) -> Decimal:
        return Decimal(registro["TRNAMT"].replace(",", "."))

    def _identificador(self, registro: Registro) -> str:
        return registro["FITID"]

    def _descricao(self, registro: Registro) -> str:
        return registro.get("MEMO") or registro.get("NAME") or "(sem descrição)"


class CriadorImportador:
    """Simple Factory: escolhe o importador pelo banco de origem do extrato.

    O banco é um dado (vem da configuração da conta), então um único ponto de
    decisão basta. Um banco novo = uma classe nova + uma linha neste dicionário.
    """

    def __init__(self) -> None:
        self._importadores = {
            Banco.NUBANK: ImportadorNubank,
            Banco.BANCO_DO_BRASIL: ImportadorBancoDoBrasil,
        }

    def criar(self, banco: Banco) -> Importador:
        if not isinstance(banco, Banco):
            raise TypeError("Informe o banco usando o enum Banco.")
        classe = self._importadores.get(banco)
        if classe is None:
            raise ValueError(f"Não existe importador para o banco {banco.value}.")
        return classe()
