"""Casos de uso: uma classe por intenção de quem usa o sistema, com um método `executar`.

Um caso de uso não contém regra de negócio (essa mora no domínio): ele busca os
objetos nos repositórios, pede a eles que executem a regra e guarda o resultado.
"""
from financeiro.aplicacao.casos_de_uso.auditoria import ListarAuditoria
from financeiro.aplicacao.casos_de_uso.contas import CadastrarConta, ListarContas
from financeiro.aplicacao.casos_de_uso.extrato import (
    ConciliarExtrato,
    ImportarExtrato,
    LancarPendenciasDoExtrato,
    PendenciaLancada,
)
from financeiro.aplicacao.casos_de_uso.lancamentos import (
    AplicarInvestimento,
    ListarLancamentosDoMes,
    ReclassificarLancamento,
    ResumoDoMes,
    RegistrarDespesa,
    RegistrarReceita,
)
from financeiro.aplicacao.casos_de_uso.relatorio_mensal import GerarRelatorioMensal

__all__ = [
    "AplicarInvestimento",
    "CadastrarConta",
    "ConciliarExtrato",
    "GerarRelatorioMensal",
    "ImportarExtrato",
    "LancarPendenciasDoExtrato",
    "ListarAuditoria",
    "ListarContas",
    "ListarLancamentosDoMes",
    "PendenciaLancada",
    "ReclassificarLancamento",
    "ResumoDoMes",
    "RegistrarDespesa",
    "RegistrarReceita",
]
