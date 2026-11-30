"""Comportamentos que só existem no SQLite (e que a suíte de contrato não cobre).

Em memória, obter() devolve o MESMO objeto que está no dicionário: uma mudança
esquecida sem atualizar() "funciona" por acaso. No banco, cada leitura é um objeto
novo, e a mudança sem atualizar() se perde. Estes testes deixam isso explícito.
"""
from datetime import date
from decimal import Decimal

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import ContaBancaria
from financeiro.dominio.forma_pagamento import Pix
from financeiro.dominio.lancamento import ContaRecorrente, Despesa, Investimento, Receita
from financeiro.dominio.rendimento import RendimentoPrefixado
from financeiro.infraestrutura.repositorios_memoria import RepositorioContaMemoria
from financeiro.infraestrutura.repositorios_sqlite import criar_esquema
from tests.infraestrutura.conftest import abrir_sqlite


def _conta(saldo="1000"):
    return ContaBancaria(nome="Nubank", instituicao="Nubank", saldo_inicial=Decimal(saldo))


def test_os_dados_sobrevivem_ao_reinicio_do_programa(tmp_path):
    arquivo = str(tmp_path / "financeiro.db")

    repos, conexao = abrir_sqlite(arquivo)
    conta = _conta("2000")
    repos.contas.adicionar(conta)
    salario = Receita(Decimal("3500"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Salário"))
    luz = ContaRecorrente(Decimal("215.30"), date(2026, 10, 1), 9, 2026, date(2026, 10, 5), conta, Pix(),
                          Categoria.criar_ou_obter("Moradia"), observacao="Conta de luz")
    rdb = Investimento(Decimal("500"), date(2026, 10, 10), conta, Categoria.criar_ou_obter("Investimentos"),
                       "RDB", estrategia_rendimento=RendimentoPrefixado(Decimal("0.009")))
    for lancamento in (salario, luz, rdb):
        repos.lancamentos.adicionar(lancamento)
    repos.contas.atualizar(conta)
    conexao.close()

    # "reinicia" o programa: conexão nova, objetos novos, nada em comum com a anterior
    Categoria.limpar_cadastros()
    repos_novos, conexao_nova = abrir_sqlite(arquivo)
    try:
        [conta_relida] = repos_novos.contas.listar()
        assert conta_relida.saldo_atual == Decimal("4784.70")  # 2000 + 3500 - 215,30 - 500
        relidos = repos_novos.lancamentos.listar_da_conta(conta_relida.id, date(2026, 10, 1), date(2026, 10, 31))
        assert [type(l) for l in relidos] == [Receita, ContaRecorrente, Investimento]
        assert relidos[1].observacao == "Conta de luz"
        assert relidos[2].indexador == "Pré-fixado (0.90% a.m.)"
    finally:
        conexao_nova.close()


def test_cada_leitura_devolve_um_objeto_novo():
    repos, _ = abrir_sqlite()
    conta = _conta()
    repos.contas.adicionar(conta)
    assert repos.contas.obter(conta.id) is not conta
    assert repos.contas.obter(conta.id) is not repos.contas.obter(conta.id)


def test_mudanca_sem_atualizar_nao_e_guardada():
    repos, _ = abrir_sqlite()
    conta = _conta("1000")
    repos.contas.adicionar(conta)

    Despesa(Decimal("300"), date(2026, 10, 3), conta, Pix(), Categoria.criar_ou_obter("Geral"))
    # esquecemos o repos.contas.atualizar(conta)

    assert conta.saldo_atual == Decimal("700")
    assert repos.contas.obter(conta.id).saldo_atual == Decimal("1000")


def test_em_memoria_a_mesma_mudanca_parece_guardada():
    """O contraponto do teste anterior: por isso o atualizar() parece inútil em memória."""
    contas = RepositorioContaMemoria()
    conta = _conta("1000")
    contas.adicionar(conta)
    Despesa(Decimal("300"), date(2026, 10, 3), conta, Pix(), Categoria.criar_ou_obter("Geral"))
    assert contas.obter(conta.id).saldo_atual == Decimal("700")


def test_dinheiro_e_guardado_como_texto_exato_e_nao_como_real():
    repos, conexao = abrir_sqlite()
    conta = _conta("0.10")
    repos.contas.adicionar(conta)
    repos.lancamentos.adicionar(Receita(Decimal("0.20"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Geral")))
    repos.contas.atualizar(conta)

    tipo_saldo, saldo = conexao.execute("SELECT typeof(saldo), saldo FROM conta").fetchone()
    tipo_valor, = conexao.execute("SELECT typeof(valor) FROM lancamento").fetchone()
    assert (tipo_saldo, tipo_valor) == ("text", "text")
    assert saldo == "0.30"


def test_criar_o_esquema_de_novo_nao_apaga_os_dados(tmp_path):
    arquivo = str(tmp_path / "financeiro.db")
    repos, conexao = abrir_sqlite(arquivo)
    repos.contas.adicionar(_conta())
    criar_esquema(conexao)
    assert len(repos.contas.listar()) == 1
    conexao.close()


def test_lancamento_aponta_para_a_conta_pelo_id():
    repos, conexao = abrir_sqlite()
    conta = _conta()
    repos.contas.adicionar(conta)
    repos.lancamentos.adicionar(Receita(Decimal("1"), date(2026, 10, 1), conta, Categoria.criar_ou_obter("Geral")))
    assert conexao.execute("SELECT conta_id, categoria FROM lancamento").fetchone() == (conta.id, "Geral")
