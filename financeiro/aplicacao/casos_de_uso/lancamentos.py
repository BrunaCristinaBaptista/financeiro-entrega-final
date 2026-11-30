"""Casos de uso que registram ou alteram lançamentos.

Os três primeiros repetem o ciclo "obter a conta → criar o lançamento → guardar o
lançamento → guardar a conta". Criar o lançamento já altera o saldo da conta (regra
do domínio), por isso a conta também precisa ser atualizada: em memória esquecer
isso passaria despercebido, no SQLite o saldo novo se perderia.
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.forma_pagamento import FormaPagamento
from financeiro.dominio.lancamento import Despesa, Investimento, Lancamento, Receita
from financeiro.dominio.rendimento import EstrategiaRendimento
from financeiro.dominio.repositorios import RepositorioConta, RepositorioLancamento


class RegistrarReceita:
    """Caso de uso: registrar uma entrada de dinheiro numa conta."""

    def __init__(self, repositorio_conta: RepositorioConta, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, conta_id: int, valor: Decimal, data: date, categoria: str,
                 observacao: Optional[str] = None) -> Receita:
        conta = self._repositorio_conta.obter(conta_id)
        receita = Receita(valor, data, conta, Categoria.criar_ou_obter(categoria), observacao=observacao)
        self._repositorio_lancamento.adicionar(receita)
        self._repositorio_conta.atualizar(conta)
        return receita


class RegistrarDespesa:
    """Caso de uso: registrar um gasto, informando como ele foi pago."""

    def __init__(self, repositorio_conta: RepositorioConta, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, conta_id: int, valor: Decimal, data: date, forma_pagamento: FormaPagamento,
                 categoria: str, observacao: Optional[str] = None) -> Despesa:
        conta = self._repositorio_conta.obter(conta_id)
        # Pergunta antes de criar: criar a despesa já debita a conta, e uma despesa
        # que o repositório recusaria não pode ter mexido no saldo.
        self._repositorio_lancamento.verificar_forma_pagamento(forma_pagamento)
        despesa = Despesa(valor, data, conta, forma_pagamento, Categoria.criar_ou_obter(categoria),
                          observacao=observacao)
        self._repositorio_lancamento.adicionar(despesa)
        self._repositorio_conta.atualizar(conta)
        return despesa


class AplicarInvestimento:
    """Caso de uso: tirar dinheiro de uma conta e aplicar num investimento."""

    def __init__(self, repositorio_conta: RepositorioConta, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_conta = repositorio_conta
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, conta_id: int, valor: Decimal, data: date, produto: str,
                 estrategia_rendimento: Optional[EstrategiaRendimento] = None,
                 data_vencimento: Optional[date] = None, categoria: str = "Investimentos") -> Investimento:
        conta = self._repositorio_conta.obter(conta_id)
        if estrategia_rendimento is not None:
            self._repositorio_lancamento.verificar_rendimento(estrategia_rendimento)
        investimento = Investimento(valor, data, conta, Categoria.criar_ou_obter(categoria), produto,
                                    estrategia_rendimento=estrategia_rendimento, data_vencimento=data_vencimento)
        self._repositorio_lancamento.adicionar(investimento)
        self._repositorio_conta.atualizar(conta)
        return investimento


class ReclassificarLancamento:
    """Caso de uso: corrigir a categoria de um lançamento (ex.: os importados como "A Classificar")."""

    def __init__(self, repositorio_lancamento: RepositorioLancamento) -> None:
        self._repositorio_lancamento = repositorio_lancamento

    def executar(self, lancamento_id: int, categoria: str) -> Lancamento:
        lancamento = self._repositorio_lancamento.obter(lancamento_id)
        lancamento.reclassificar(Categoria.criar_ou_obter(categoria))
        self._repositorio_lancamento.atualizar(lancamento)
        return lancamento
