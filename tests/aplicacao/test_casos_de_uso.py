"""Testes dos casos de uso, rodando contra as duas configurações de armazenamento.

A aplicação é montada pela raiz de composição, como o programa de verdade. Onde o
teste precisa controlar um colaborador (leitor de arquivo, exportador), o caso de
uso é montado à mão com um dublê no lugar da peça real.
"""
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from financeiro.aplicacao.casos_de_uso import (
    AplicarInvestimento,
    CadastrarConta,
    ConciliarExtrato,
    GerarRelatorioMensal,
    ImportarExtrato,
    LancarPendenciasDoExtrato,
    ReclassificarLancamento,
    RegistrarDespesa,
    RegistrarReceita,
)
from financeiro.aplicacao.portas import BarramentoEventos, Leitor
from financeiro.composicao import ARMAZENAMENTOS, montar_aplicacao
from financeiro.dominio.cartao import Cartao
from financeiro.dominio.categoria import Categoria
from financeiro.dominio.classificacao import CategoriaProvisoria, PorPalavraChave, montar_corrente
from financeiro.dominio.conciliador import ResultadoConciliacao, StatusConciliacao
from financeiro.dominio.eventos import ExtratoConciliado, LancamentoReclassificado, LancamentoRegistrado
from financeiro.dominio.extrato import Banco, ItemExtrato
from financeiro.dominio.forma_pagamento import CartaoCredito, Pix
from financeiro.dominio.rendimento import RendimentoPosfixado, RendimentoPrefixado
from financeiro.dominio.repositorios import ContaNaoEncontradaError, LancamentoNaoPersistivelError
from financeiro.infraestrutura.importadores import CriadorImportador
from tests.infraestrutura.conftest import abrir_sqlite, montar_repositorios

DADOS = Path(__file__).resolve().parents[2] / "dados"
OUTUBRO = (date(2026, 10, 1), date(2026, 10, 31))


@pytest.fixture(autouse=True)
def reset_categorias():
    Categoria.limpar_cadastros()


@pytest.fixture(params=ARMAZENAMENTOS)
def app(request):
    """A aplicação inteira, montada pela raiz de composição."""
    aplicacao = montar_aplicacao(request.param)
    yield aplicacao
    aplicacao.fechar()


@pytest.fixture(params=ARMAZENAMENTOS)
def repos(request):
    """Só os repositórios, para montar um caso de uso à mão (com um dublê, ou para conferir o que foi guardado)."""
    return montar_repositorios(request.param)


class BarramentoEspiao(BarramentoEventos):
    """Só guarda o que recebeu: testa quem PUBLICA sem nenhum manipulador envolvido."""

    def __init__(self, repositorio_lancamento=None):
        self.publicados = []
        self._repositorio_lancamento = repositorio_lancamento
        self.guardado_ao_publicar = []

    def inscrever(self, tipo_evento, manipulador):
        raise NotImplementedError

    def publicar(self, evento):
        self.publicados.append(evento)
        if self._repositorio_lancamento is not None and hasattr(evento, "lancamento_id"):
            # o fato precisa já estar guardado quando é anunciado
            self.guardado_ao_publicar.append(self._repositorio_lancamento.obter(evento.lancamento_id))


def para_registrar(repos, barramento=None):
    """Os quatro colaboradores dos casos de uso de registro."""
    return repos.contas, repos.lancamentos, repos.transacao, barramento or BarramentoEspiao()


def conta_nubank(app, saldo="2000"):
    return app.cadastrar_conta.executar("Conta Nubank", Decimal(saldo), instituicao="Nubank")


# ---------- dublês ----------

class LeitorFake(Leitor):
    """Devolve registros fixos, sem abrir arquivo nenhum."""

    formato = "FAKE"

    def __init__(self, registros):
        self.registros = registros
        self.caminhos_lidos = []

    def ler(self, caminho):
        self.caminhos_lidos.append(caminho)
        return self.registros


class FabricaLeitorFake:
    def __init__(self, leitor):
        self.leitor = leitor

    def criar_para(self, caminho):
        return self.leitor


class ExportadorEspiao:
    """Não grava nada: só registra o relatório recebido."""

    def __init__(self):
        self.recebidos = []

    def exportar(self, relatorio, pasta, nome="relatorio"):
        self.recebidos.append((relatorio, nome))
        return Path(pasta) / f"{nome}.espiao"


REGISTROS_NUBANK = [
    {"Data": "01/10/2026", "Valor": "1000.00", "Identificador": "a", "Descrição": "SALARIO"},
    {"Data": "02/10/2026", "Valor": "-50.00", "Identificador": "b", "Descrição": "MERCADO"},
]


# =====================================================================
# Contas
# =====================================================================

def test_cadastrar_conta_bancaria_e_carteira(app):
    nubank = conta_nubank(app)
    bolso = app.cadastrar_conta.executar("Bolso", Decimal("50"))
    assert [(c.id, c.nome, c.permite_pagamento_eletronico) for c in app.listar_contas.executar()] == \
        [(nubank.id, "Conta Nubank", True), (bolso.id, "Bolso", False)]


# =====================================================================
# Lançamentos: o saldo novo da conta precisa ser guardado junto
# =====================================================================

def test_registrar_receita_guarda_o_lancamento_e_o_novo_saldo(app):
    conta = conta_nubank(app, "100")
    receita = app.registrar_receita.executar(conta.id, Decimal("50.25"), date(2026, 10, 1), "Salário")
    assert receita.id is not None
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("150.25")


def test_registrar_despesa_guarda_o_novo_saldo(app):
    conta = conta_nubank(app, "100")
    app.registrar_despesa.executar(conta.id, Decimal("30"), date(2026, 10, 2), Pix(), "Mercado")
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("70")


def test_aplicar_investimento_guarda_o_novo_saldo(app):
    conta = conta_nubank(app, "1000")
    inv = app.aplicar_investimento.executar(conta.id, Decimal("500"), date(2026, 10, 10), "RDB",
                                            estrategia_rendimento=RendimentoPrefixado(Decimal("0.009")))
    assert inv.indexador == "Pré-fixado (0.90% a.m.)"
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("500")


def test_lancamento_em_conta_inexistente_falha(app):
    with pytest.raises(ContaNaoEncontradaError):
        app.registrar_receita.executar(99, Decimal("1"), date(2026, 10, 1), "Geral")


def test_despesa_recusada_nao_mexe_no_saldo(repos):
    """Criar a despesa já debitaria a conta (e registraria a compra no cartão); por isso
    a recusa vem antes de criar. Em memória o objeto guardado é o mesmo que seria
    alterado: sem a verificação prévia, o saldo e o limite mudariam sem lançamento.
    """
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    cartao = Cartao("Roxinho", Decimal("1000"), 25, conta)

    with pytest.raises(LancamentoNaoPersistivelError, match="cartões e faturas"):
        RegistrarDespesa(*para_registrar(repos)).executar(
            conta.id, Decimal("60"), date(2026, 10, 18), CartaoCredito(cartao), "Lazer")

    assert repos.contas.obter(conta.id).saldo_atual == Decimal("1000")
    assert cartao.limite_disponivel == Decimal("1000")
    assert repos.lancamentos.listar() == []


def test_investimento_recusado_nao_mexe_no_saldo(app):
    conta = conta_nubank(app, "1000")
    with pytest.raises(LancamentoNaoPersistivelError):
        app.aplicar_investimento.executar(conta.id, Decimal("100"), date(2026, 10, 1), "CDB",
                                          estrategia_rendimento=RendimentoPosfixado(Decimal("1.1"), [Decimal("0.01")]))
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("1000")


def test_reclassificar_lancamento_guarda_a_categoria_nova(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    despesa = RegistrarDespesa(*para_registrar(repos)).executar(
        conta.id, Decimal("45"), date(2026, 10, 12), Pix(), "A Classificar")

    ReclassificarLancamento(repos.lancamentos, BarramentoEspiao()).executar(despesa.id, "Saúde")
    assert repos.lancamentos.obter(despesa.id).categoria.nome == "Saúde"


def test_registrar_e_aplicar_guardam_o_lancamento_completo(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    receita = RegistrarReceita(*para_registrar(repos)).executar(
        conta.id, Decimal("10"), date(2026, 10, 1), "Salário", observacao="Outubro")
    inv = AplicarInvestimento(*para_registrar(repos)).executar(
        conta.id, Decimal("100"), date(2026, 10, 2), "RDB", estrategia_rendimento=RendimentoPrefixado(Decimal("0.01")))

    assert repos.lancamentos.obter(receita.id).observacao == "Outubro"
    assert repos.lancamentos.obter(inv.id).produto == "RDB"


# =====================================================================
# Extrato: importar, conciliar, lançar pendências
# =====================================================================

@pytest.mark.parametrize("arquivo, banco, quantidade", [
    ("extrato_nubank_2026_10.csv", Banco.NUBANK, 9),
    ("extrato_nubank_2026_10.json", Banco.NUBANK, 9),
    ("extrato_bb_2026_10.ofx", Banco.BANCO_DO_BRASIL, 3),
])
def test_importar_extrato_escolhe_leitor_pelo_arquivo_e_importador_pelo_banco(app, arquivo, banco, quantidade):
    assert len(app.importar_extrato.executar(DADOS / arquivo, banco)) == quantidade


def test_importar_extrato_com_leitor_fake_dispensa_arquivo():
    leitor = LeitorFake(REGISTROS_NUBANK)
    importar = ImportarExtrato(FabricaLeitorFake(leitor), CriadorImportador())
    itens = importar.executar(Path("nao/existe.csv"), Banco.NUBANK)
    assert [i.valor for i in itens] == [Decimal("1000.00"), Decimal("-50.00")]
    assert leitor.caminhos_lidos == [Path("nao/existe.csv")]


def test_conciliar_usa_os_lancamentos_guardados_da_conta_e_do_periodo(repos):
    """Com um leitor fake no lugar do arquivo, e os repositórios reais (memória e SQLite)."""
    cadastrar = CadastrarConta(repos.contas)
    receita = RegistrarReceita(*para_registrar(repos)).executar
    conta = cadastrar.executar("Conta Nubank", Decimal("100"), instituicao="Nubank")
    outra = cadastrar.executar("Outra", Decimal("100"), instituicao="Nubank")
    receita(conta.id, Decimal("1000"), date(2026, 10, 1), "Salário")
    RegistrarDespesa(*para_registrar(repos)).executar(conta.id, Decimal("50"), date(2026, 10, 2), Pix(), "Mercado")
    receita(conta.id, Decimal("1000"), date(2026, 11, 1), "Salário")   # outro mês
    receita(outra.id, Decimal("1000"), date(2026, 10, 1), "Salário")   # outra conta

    conciliar = ConciliarExtrato(
        ImportarExtrato(FabricaLeitorFake(LeitorFake(REGISTROS_NUBANK)), CriadorImportador()),
        repos.contas, repos.lancamentos, BarramentoEspiao(),
    )
    resultado = conciliar.executar(Path("qualquer.csv"), Banco.NUBANK, conta.id, *OUTUBRO)
    assert resultado.status is StatusConciliacao.CONCILIADO
    assert len(resultado.conciliados) == 2


def test_conciliar_o_extrato_de_exemplo(app):
    conta = conta_nubank(app)
    app.registrar_receita.executar(conta.id, Decimal("3500"), date(2026, 10, 1), "Salário")
    app.registrar_despesa.executar(conta.id, Decimal("1200"), date(2026, 10, 3), Pix(), "Moradia")
    app.registrar_receita.executar(conta.id, Decimal("150"), date(2026, 10, 20), "Freelas")
    app.registrar_receita.executar(conta.id, Decimal("200"), date(2026, 10, 30), "Vendas")

    resultado = app.conciliar_extrato.executar(DADOS / "extrato_nubank_2026_10.csv", Banco.NUBANK,
                                               conta.id, *OUTUBRO, tolerancia_dias=1)
    assert len(resultado.conciliados) == 3                       # 3500, 1200 e o freela (1 dia depois)
    assert len(resultado.pendentes_no_extrato) == 6
    assert [m.valor for m in resultado.pendentes_no_sistema] == [Decimal("200")]


def test_conciliar_carteira_fisica_falha(app):
    bolso = app.cadastrar_conta.executar("Bolso", Decimal("50"))
    with pytest.raises(TypeError, match="não é bancária"):
        app.conciliar_extrato.executar(DADOS / "extrato_nubank_2026_10.csv", Banco.NUBANK, bolso.id, *OUTUBRO)


def test_lancar_pendencias_e_conciliar_de_novo_fica_tudo_conciliado(app):
    conta = conta_nubank(app, "5000")
    extrato = DADOS / "extrato_nubank_2026_10.csv"
    primeira = app.conciliar_extrato.executar(extrato, Banco.NUBANK, conta.id, *OUTUBRO)
    assert len(primeira.pendentes_no_extrato) == 9

    lancadas = app.lancar_pendencias_do_extrato.executar(conta.id, primeira.pendentes_no_extrato)
    assert len(lancadas) == 9 and all(p.lancamento.id is not None for p in lancadas)
    # a corrente de classificação: o que tem palavra-chave é classificado, o resto fica provisório
    assert [p.lancamento.categoria.nome for p in lancadas] == [
        "A Classificar", "A Classificar", "A Classificar", "Alimentação", "A Classificar",
        "Saúde", "Cartão de Crédito", "A Classificar", "Tarifas Bancárias"]
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("6266.90")  # 5000 + saldo do extrato

    segunda = app.conciliar_extrato.executar(extrato, Banco.NUBANK, conta.id, *OUTUBRO)
    assert segunda.status is StatusConciliacao.CONCILIADO


# =====================================================================
# Relatório mensal
# =====================================================================

def test_gerar_relatorio_mensal_usa_so_os_lancamentos_do_mes(repos):
    """Com um exportador espião no lugar do que grava arquivo."""
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    RegistrarReceita(*para_registrar(repos)).executar(conta.id, Decimal("500"), date(2026, 10, 1), "Salário")
    registrar = RegistrarDespesa(*para_registrar(repos))
    registrar.executar(conta.id, Decimal("100"), date(2026, 10, 31), Pix(), "Mercado")
    registrar.executar(conta.id, Decimal("999"), date(2026, 11, 1), Pix(), "Mercado")  # fora do mês

    espiao = ExportadorEspiao()
    caminho = GerarRelatorioMensal(repos.lancamentos, espiao).executar(10, 2026, Path("saida"), ResultadoConciliacao())

    [(relatorio, nome)] = espiao.recebidos
    assert nome == "relatorio_2026_10"
    assert caminho == Path("saida/relatorio_2026_10.espiao")
    assert relatorio.fechamento.total_receitas == Decimal("500")
    assert relatorio.fechamento.total_despesas == Decimal("100")


def test_gerar_relatorio_mensal_grava_o_arquivo(app, tmp_path):
    conta = conta_nubank(app)
    app.registrar_receita.executar(conta.id, Decimal("3500"), date(2026, 10, 1), "Salário")
    caminho = app.gerar_relatorio_mensal.executar(10, 2026, tmp_path)
    assert caminho == tmp_path / "relatorio_2026_10.html"
    assert "R$ 3.500,00" in caminho.read_text(encoding="utf-8")


# =====================================================================
# Entrega final: quem PUBLICA os eventos, e a atomicidade das gravações
# =====================================================================

def test_registrar_publica_lancamento_registrado_depois_de_guardar(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    espiao = BarramentoEspiao(repos.lancamentos)
    despesa = RegistrarDespesa(*para_registrar(repos, espiao)).executar(
        conta.id, Decimal("89.90"), date(2026, 10, 8), Pix(), "Alimentação")

    [evento] = espiao.publicados
    assert evento == LancamentoRegistrado.de(despesa)
    # quando o evento saiu, o lançamento já podia ser relido do repositório
    assert [l.id for l in espiao.guardado_ao_publicar] == [despesa.id]


def test_os_tres_registros_publicam_o_tipo_certo(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    espiao = BarramentoEspiao()
    RegistrarReceita(*para_registrar(repos, espiao)).executar(conta.id, Decimal("10"), date(2026, 10, 1), "Salário")
    AplicarInvestimento(*para_registrar(repos, espiao)).executar(conta.id, Decimal("100"), date(2026, 10, 2), "RDB")
    assert [(e.tipo, e.e_despesa) for e in espiao.publicados] == [("Receita", False), ("Investimento", False)]


def test_despesa_recusada_nao_publica_nada(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("10"), instituicao="Nubank")
    espiao = BarramentoEspiao()
    with pytest.raises(ValueError, match="Saldo insuficiente"):
        RegistrarDespesa(*para_registrar(repos, espiao)).executar(
            conta.id, Decimal("50"), date(2026, 10, 2), Pix(), "Mercado")
    assert espiao.publicados == []


def test_reclassificar_publica_o_fato_so_quando_a_categoria_muda(repos):
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    despesa = RegistrarDespesa(*para_registrar(repos)).executar(
        conta.id, Decimal("45"), date(2026, 10, 12), Pix(), "A Classificar")
    espiao = BarramentoEspiao()
    reclassificar = ReclassificarLancamento(repos.lancamentos, espiao)

    reclassificar.executar(despesa.id, "Saúde")
    reclassificar.executar(despesa.id, "saude")  # mesma categoria (sem acento): nada mudou
    [evento] = espiao.publicados
    assert isinstance(evento, LancamentoReclassificado)
    assert (evento.categoria_anterior, evento.categoria_nova) == ("A Classificar", "Saúde")


def test_conciliar_publica_extrato_conciliado(repos):
    conta = CadastrarConta(repos.contas).executar("Conta Nubank", Decimal("100"), instituicao="Nubank")
    espiao = BarramentoEspiao()
    conciliar = ConciliarExtrato(
        ImportarExtrato(FabricaLeitorFake(LeitorFake(REGISTROS_NUBANK)), CriadorImportador()),
        repos.contas, repos.lancamentos, espiao)
    conciliar.executar(Path("qualquer.csv"), Banco.NUBANK, conta.id, *OUTUBRO)
    [evento] = espiao.publicados
    assert isinstance(evento, ExtratoConciliado)
    assert (evento.conta_id, evento.pendentes_no_extrato) == (conta.id, 2)


def test_lancar_pendencias_usa_o_classificador_injetado_e_publica_um_evento_por_lancamento(repos):
    conta = CadastrarConta(repos.contas).executar("Conta Nubank", Decimal("100"), instituicao="Nubank")
    itens = [ItemExtrato("T1", date(2026, 10, 1), Decimal("1000"), "Salário"),
             ItemExtrato("T2", date(2026, 10, 2), Decimal("-50"), "Tarifa")]
    espiao = BarramentoEspiao()
    lancar = LancarPendenciasDoExtrato(repos.contas, repos.lancamentos,
                                       montar_corrente(PorPalavraChave({"tarifa": "Tarifas"}), CategoriaProvisoria()),
                                       repos.transacao, espiao)
    lancadas = lancar.executar(conta.id, itens)

    assert [(p.lancamento.categoria.nome, p.classificacao.regra) for p in lancadas] == [
        ("A Classificar", "sem regra"), ("Tarifas", "palavra-chave")]
    assert [e.lancamento_id for e in espiao.publicados] == [p.lancamento.id for p in lancadas]
    assert repos.contas.obter(conta.id).saldo_atual == Decimal("1050")


# ---------- atomicidade (só o SQLite desfaz de verdade) ----------

class ContasQueFalhamAoAtualizar:
    """Repositório de contas que delega tudo, mas falha no atualizar (simula uma queda no meio)."""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, nome):
        return getattr(self._real, nome)

    def atualizar(self, conta):
        raise RuntimeError("o disco encheu")


def test_sqlite_lancamento_e_saldo_sao_gravados_juntos_ou_nada():
    repos, _ = abrir_sqlite()
    conta = CadastrarConta(repos.contas).executar("Nubank", Decimal("1000"), instituicao="Nubank")
    espiao = BarramentoEspiao()
    registrar = RegistrarDespesa(ContasQueFalhamAoAtualizar(repos.contas), repos.lancamentos,
                                 repos.transacao, espiao)

    with pytest.raises(RuntimeError, match="disco"):
        registrar.executar(conta.id, Decimal("300"), date(2026, 10, 3), Pix(), "Moradia")

    assert repos.lancamentos.listar() == []                               # o INSERT foi desfeito
    assert repos.contas.obter(conta.id).saldo_atual == Decimal("1000")
    assert espiao.publicados == []                                        # e nenhum fato foi anunciado


def test_sqlite_lancar_pendencias_e_tudo_ou_nada():
    repos, _ = abrir_sqlite()
    conta = CadastrarConta(repos.contas).executar("Conta Nubank", Decimal("100"), instituicao="Nubank")
    itens = [ItemExtrato("T1", date(2026, 10, 1), Decimal("10"), "Ok"),
             ItemExtrato("T2", date(2026, 10, 2), Decimal("-50"), "Explode")]

    class ClassificadorQueFalha(CategoriaProvisoria):
        def _tentar(self, item):
            if item.descricao_bruta == "Explode":
                raise RuntimeError("regra quebrada")
            return super()._tentar(item)

    lancar = LancarPendenciasDoExtrato(repos.contas, repos.lancamentos, ClassificadorQueFalha(),
                                       repos.transacao, BarramentoEspiao())
    with pytest.raises(RuntimeError):
        lancar.executar(conta.id, itens)
    assert repos.lancamentos.listar() == []  # o primeiro item, já inserido, também foi desfeito


# =====================================================================
# Consultas
# =====================================================================

def test_listar_lancamentos_do_mes(app):
    conta = conta_nubank(app)
    app.registrar_receita.executar(conta.id, Decimal("10"), date(2026, 10, 31), "Salário")
    app.registrar_receita.executar(conta.id, Decimal("20"), date(2026, 11, 1), "Salário")
    resumo = app.listar_lancamentos_do_mes.executar(10, 2026)
    assert [l.valor for l in resumo.lancamentos] == [Decimal("10")]
    with pytest.raises(ValueError, match="entre 1 e 12"):
        app.listar_lancamentos_do_mes.executar(13, 2026)


def test_listar_auditoria_mostra_os_fatos_na_ordem(app):
    conta = conta_nubank(app)
    app.registrar_receita.executar(conta.id, Decimal("10"), date(2026, 10, 1), "Salário")
    [linha] = app.listar_auditoria.executar()
    assert linha.startswith("LancamentoRegistrado: lançamento 1 (Receita) de R$ 10,00")
