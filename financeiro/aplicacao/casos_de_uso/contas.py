"""Casos de uso sobre contas."""
from decimal import Decimal
from typing import List, Optional

from financeiro.dominio.conta import CarteiraFisica, Conta, ContaBancaria
from financeiro.dominio.repositorios import RepositorioConta


class CadastrarConta:
    """Caso de uso: abrir uma conta bancária ou uma carteira física."""

    def __init__(self, repositorio_conta: RepositorioConta) -> None:
        self._repositorio_conta = repositorio_conta

    def executar(
        self,
        nome: str,
        saldo_inicial: Decimal = Decimal("0"),
        instituicao: Optional[str] = None,
        agencia: Optional[str] = None,
        numero_conta: Optional[str] = None,
    ) -> Conta:
        """Com instituição, abre uma conta bancária; sem instituição, uma carteira física."""
        if instituicao is None:
            conta: Conta = CarteiraFisica(nome=nome, saldo_inicial=saldo_inicial)
        else:
            conta = ContaBancaria(nome=nome, instituicao=instituicao, saldo_inicial=saldo_inicial,
                                  agencia=agencia, numero_conta=numero_conta)
        self._repositorio_conta.adicionar(conta)
        return conta


class ListarContas:
    """Caso de uso: ver as contas e seus saldos."""

    def __init__(self, repositorio_conta: RepositorioConta) -> None:
        self._repositorio_conta = repositorio_conta

    def executar(self) -> List[Conta]:
        return self._repositorio_conta.listar()
