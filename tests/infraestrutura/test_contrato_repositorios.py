"""Suíte de contrato: a mesma bateria roda contra TODAS as implementações dos repositórios.

Uma implementação nova só é aceita se passar aqui. Os testes comparam atributos (e
não a identidade dos objetos), porque um repositório em banco devolve um objeto novo
a cada leitura.
"""
from datetime import date
from decimal import Decimal

import pytest

from financeiro.dominio.cartao import Cartao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import CarteiraFisica, ContaBancaria
from financeiro.dominio.estabelecimento import Estabelecimento
from financeiro.dominio.forma_pagamento import CartaoCredito, CartaoDebito, Dinheiro, Pix, Transferencia
from financeiro.dominio.juros import JurosSimples
from financeiro.dominio.lancamento import ContaRecorrente, Despesa, GastoFixo, Investimento, Receita
from financeiro.dominio.rendimento import (
    RendimentoPosfixado,
    RendimentoPoupanca,
    RendimentoPrefixado,
    SemRendimento,
)
from financeiro.dominio.repositorios import (
    ContaNaoEncontradaError,
    LancamentoNaoEncontradoError,
    LancamentoNaoPersistivelError,
)


def cat(nome="Geral"):
    return Categoria.criar_ou_obter(nome)


def conta_guardada(repos, saldo="5000.00", nome="Nubank"):
    conta = ContaBancaria(nome=nome, instituicao="Nubank", saldo_inicial=Decimal(saldo),
                          agencia="0001", numero_conta="1234-5")
    repos.contas.adicionar(conta)
    return conta


# =====================================================================
# Contas
# =====================================================================

class TestRepositorioConta:

    def test_adicionar_atribui_identidades_diferentes(self, repos):
        a = conta_guardada(repos, nome="A")
        b = conta_guardada(repos, nome="B")
        assert a.id is not None and b.id is not None
        assert a.id != b.id

    def test_obter_devolve_a_conta_bancaria_completa(self, repos):
        conta = conta_guardada(repos, saldo="1234.56")
        relida = repos.contas.obter(conta.id)
        assert isinstance(relida, ContaBancaria)
        assert (relida.id, relida.nome, relida.instituicao, relida.agencia, relida.numero_conta) == \
            (conta.id, "Nubank", "Nubank", "0001", "1234-5")
        assert relida.saldo_atual == Decimal("1234.56")

    def test_carteira_fisica_volta_como_carteira_fisica(self, repos):
        carteira = CarteiraFisica(nome="Bolso", saldo_inicial=Decimal("80"))
        repos.contas.adicionar(carteira)
        relida = repos.contas.obter(carteira.id)
        assert isinstance(relida, CarteiraFisica)
        assert relida.saldo_atual == Decimal("80")

    def test_listar_na_ordem_em_que_foram_guardadas(self, repos):
        nomes = ["Nubank", "Banco do Brasil", "Inter"]
        for nome in nomes:
            conta_guardada(repos, nome=nome)
        assert [c.nome for c in repos.contas.listar()] == nomes

    def test_atualizar_registra_o_novo_saldo(self, repos):
        conta = conta_guardada(repos, saldo="100")
        conta.creditar(Decimal("50.25"))
        repos.contas.atualizar(conta)
        assert repos.contas.obter(conta.id).saldo_atual == Decimal("150.25")

    def test_obter_inexistente_falha(self, repos):
        with pytest.raises(ContaNaoEncontradaError):
            repos.contas.obter(99)

    def test_atualizar_conta_nunca_adicionada_falha(self, repos):
        with pytest.raises(ContaNaoEncontradaError):
            repos.contas.atualizar(ContaBancaria(nome="Solta", instituicao="X"))

    def test_conta_nao_pode_ser_adicionada_duas_vezes(self, repos):
        conta = conta_guardada(repos)
        with pytest.raises(ValueError, match="já possui identidade"):
            repos.contas.adicionar(conta)


# =====================================================================
# Lançamentos
# =====================================================================

class TestRepositorioLancamento:

    def test_adicionar_atribui_identidade(self, repos):
        conta = conta_guardada(repos)
        receita = Receita(Decimal("100"), date(2026, 10, 1), conta, cat())
        repos.lancamentos.adicionar(receita)
        assert receita.id is not None

    def test_receita_volta_completa(self, repos):
        conta = conta_guardada(repos)
        receita = Receita(Decimal("3500.10"), date(2026, 10, 1), conta, cat("Salário"), observacao="Outubro")
        repos.lancamentos.adicionar(receita)

        relida = repos.lancamentos.obter(receita.id)
        assert isinstance(relida, Receita)
        assert relida.valor == Decimal("3500.10")
        assert relida.data == date(2026, 10, 1)
        assert relida.conta.id == conta.id
        assert relida.categoria.nome == "Salário"
        assert relida.observacao == "Outubro"

    @pytest.mark.parametrize("forma", [Pix, CartaoDebito, Transferencia])
    def test_despesa_volta_com_a_forma_de_pagamento(self, repos, forma):
        conta = conta_guardada(repos)
        despesa = Despesa(Decimal("89.90"), date(2026, 10, 8), conta, forma(), cat("Mercado"))
        repos.lancamentos.adicionar(despesa)

        relida = repos.lancamentos.obter(despesa.id)
        assert isinstance(relida, Despesa)
        assert type(relida.forma_pagamento) is forma
        assert relida.estabelecimento is None

    def test_despesa_em_dinheiro_na_carteira(self, repos):
        carteira = CarteiraFisica(nome="Bolso", saldo_inicial=Decimal("50"))
        repos.contas.adicionar(carteira)
        despesa = Despesa(Decimal("12.50"), date(2026, 10, 2), carteira, Dinheiro(), cat("Lanche"))
        repos.lancamentos.adicionar(despesa)
        relida = repos.lancamentos.obter(despesa.id)
        assert type(relida.forma_pagamento) is Dinheiro
        assert isinstance(relida.conta, CarteiraFisica)

    def test_gasto_fixo_volta_com_as_parcelas(self, repos):
        conta = conta_guardada(repos)
        gasto = GastoFixo(Decimal("520.00"), Decimal("500.00"), 3, 12, date(2026, 10, 10), conta, Pix(), cat("Carro"))
        repos.lancamentos.adicionar(gasto)

        relido = repos.lancamentos.obter(gasto.id)
        assert isinstance(relido, GastoFixo)
        assert (relido.valor_esperado, relido.numero_parcela, relido.total_parcelas) == (Decimal("500.00"), 3, 12)
        assert relido.diferenca_encargos == Decimal("20.00")

    def test_conta_recorrente_volta_com_vencimento_e_competencia(self, repos):
        conta = conta_guardada(repos)
        luz = ContaRecorrente(Decimal("215.30"), date(2026, 10, 1), 9, 2026, date(2026, 10, 5), conta, Pix(), cat("Moradia"))
        repos.lancamentos.adicionar(luz)

        relida = repos.lancamentos.obter(luz.id)
        assert isinstance(relida, ContaRecorrente)
        assert relida.data_vencimento == date(2026, 10, 1)
        assert relida.competencia_formatada == "09/2026"
        assert relida.pago_com_atraso

    @pytest.mark.parametrize("estrategia", [
        SemRendimento(), RendimentoPoupanca(), RendimentoPrefixado(Decimal("0.009")),
    ], ids=["sem", "poupanca", "prefixado"])
    def test_investimento_volta_com_a_estrategia_de_rendimento(self, repos, estrategia):
        conta = conta_guardada(repos)
        inv = Investimento(Decimal("1000"), date(2026, 1, 10), conta, cat("Investimentos"), "CDB",
                           estrategia_rendimento=estrategia, data_vencimento=date(2027, 1, 10))
        repos.lancamentos.adicionar(inv)

        relido = repos.lancamentos.obter(inv.id)
        assert isinstance(relido, Investimento)
        assert type(relido.estrategia_rendimento) is type(estrategia)
        assert relido.indexador == estrategia.descricao
        assert relido.data_vencimento == date(2027, 1, 10)
        assert relido.saldo_em(date(2027, 1, 10)) == inv.saldo_em(date(2027, 1, 10))

    def test_reler_um_lancamento_nao_movimenta_o_saldo_de_novo(self, repos):
        conta = conta_guardada(repos, saldo="1000")
        despesa = Despesa(Decimal("300"), date(2026, 10, 3), conta, Pix(), cat())
        repos.lancamentos.adicionar(despesa)
        repos.contas.atualizar(conta)

        relida = repos.lancamentos.obter(despesa.id)
        repos.lancamentos.listar()
        assert relida.conta.saldo_atual == Decimal("700")
        assert repos.contas.obter(conta.id).saldo_atual == Decimal("700")

    def test_listar_na_ordem_em_que_foram_guardados(self, repos):
        conta = conta_guardada(repos)
        valores = [Decimal("30"), Decimal("10"), Decimal("20")]
        for v in valores:
            repos.lancamentos.adicionar(Receita(v, date(2026, 10, 1), conta, cat()))
        assert [l.valor for l in repos.lancamentos.listar()] == valores

    def test_listar_por_periodo_inclui_os_limites_e_ordena_por_data(self, repos):
        conta = conta_guardada(repos)
        for dia_mes in [(10, 31), (9, 30), (10, 1), (11, 1), (10, 15)]:
            repos.lancamentos.adicionar(Receita(Decimal("1"), date(2026, *dia_mes), conta, cat()))

        datas = [l.data for l in repos.lancamentos.listar_por_periodo(date(2026, 10, 1), date(2026, 10, 31))]
        assert datas == [date(2026, 10, 1), date(2026, 10, 15), date(2026, 10, 31)]

    def test_listar_da_conta_filtra_conta_e_periodo(self, repos):
        nubank = conta_guardada(repos, nome="Nubank")
        bb = conta_guardada(repos, nome="BB")
        do_nubank = Receita(Decimal("1"), date(2026, 10, 5), nubank, cat())
        for l in (do_nubank,
                  Receita(Decimal("2"), date(2026, 10, 5), bb, cat()),
                  Receita(Decimal("3"), date(2026, 11, 5), nubank, cat())):
            repos.lancamentos.adicionar(l)

        encontrados = repos.lancamentos.listar_da_conta(nubank.id, date(2026, 10, 1), date(2026, 10, 31))
        assert [l.id for l in encontrados] == [do_nubank.id]

    def test_atualizar_registra_a_reclassificacao(self, repos):
        conta = conta_guardada(repos)
        despesa = Despesa(Decimal("45"), date(2026, 10, 12), conta, Pix(), cat("A Classificar"))
        repos.lancamentos.adicionar(despesa)

        despesa.reclassificar(cat("Saúde"))
        repos.lancamentos.atualizar(despesa)
        assert repos.lancamentos.obter(despesa.id).categoria.nome == "Saúde"

    def test_atualizar_registra_o_rendimento_do_investimento(self, repos):
        conta = conta_guardada(repos)
        inv = Investimento(Decimal("1000"), date(2026, 1, 10), conta, cat("Investimentos"), "CDB",
                           estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")))
        repos.lancamentos.adicionar(inv)

        inv.atualizar_rendimento_ate(date(2027, 1, 10))
        repos.lancamentos.atualizar(inv)
        assert repos.lancamentos.obter(inv.id).saldo_atualizado == Decimal("1126.83")

    def test_obter_inexistente_falha(self, repos):
        with pytest.raises(LancamentoNaoEncontradoError):
            repos.lancamentos.obter(99)

    def test_atualizar_lancamento_nunca_adicionado_falha(self, repos):
        conta = conta_guardada(repos)
        with pytest.raises(LancamentoNaoEncontradoError):
            repos.lancamentos.atualizar(Receita(Decimal("1"), date(2026, 10, 1), conta, cat()))

    def test_conta_precisa_ser_guardada_antes_do_lancamento(self, repos):
        solta = ContaBancaria(nome="Solta", instituicao="X", saldo_inicial=Decimal("10"))
        with pytest.raises(ContaNaoEncontradaError):
            repos.lancamentos.adicionar(Receita(Decimal("1"), date(2026, 10, 1), solta, cat()))


# =====================================================================
# O que esta etapa decidiu não guardar: as duas implementações recusam igual
# =====================================================================

class TestLancamentosNaoPersistiveis:

    def test_despesa_no_cartao_de_credito_e_recusada(self, repos):
        conta = conta_guardada(repos)
        cartao = Cartao("Roxinho", Decimal("1000"), 25, conta)
        despesa = Despesa(Decimal("60"), date(2026, 10, 18), conta, CartaoCredito(cartao), cat())
        with pytest.raises(LancamentoNaoPersistivelError, match="cartões e faturas"):
            repos.lancamentos.adicionar(despesa)
        assert repos.lancamentos.listar() == []

    def test_despesa_com_estabelecimento_e_recusada(self, repos):
        conta = conta_guardada(repos)
        mercado = Estabelecimento(nome="Mercado Bom Preço", categoria_padrao=cat("Alimentação"))
        despesa = Despesa(Decimal("10"), date(2026, 10, 1), conta, Pix(), estabelecimento=mercado)
        with pytest.raises(LancamentoNaoPersistivelError, match="estabelecimento"):
            repos.lancamentos.adicionar(despesa)

    @pytest.mark.parametrize("estrategia", [
        RendimentoPosfixado(Decimal("1.10"), [Decimal("0.01")]),
        RendimentoPrefixado(Decimal("0.01"), juros=JurosSimples()),
    ], ids=["posfixado", "prefixado-juros-simples"])
    def test_investimento_com_rendimento_nao_suportado_e_recusado(self, repos, estrategia):
        conta = conta_guardada(repos)
        inv = Investimento(Decimal("100"), date(2026, 10, 1), conta, cat(), "CDB", estrategia_rendimento=estrategia)
        with pytest.raises(LancamentoNaoPersistivelError, match="ainda não são guardados"):
            repos.lancamentos.adicionar(inv)
