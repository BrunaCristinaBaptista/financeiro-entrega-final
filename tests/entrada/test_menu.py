"""O menu sem teclado nem tela: uma sessão escrita de antemão no lugar do input, uma lista no lugar do print."""
from decimal import Decimal

import pytest

from financeiro.composicao import montar_aplicacao
from financeiro.entrada.cenario import ORCAMENTOS
from financeiro.entrada.menu import Menu


class Roteiro:
    """Cada chamada devolve a próxima resposta; no fim, "0" (sair)."""

    def __init__(self, *respostas: str) -> None:
        self._respostas = iter([*respostas, "0"])

    def __call__(self, pergunta: str) -> str:
        return next(self._respostas)


@pytest.fixture
def app():
    app = montar_aplicacao("memoria", orcamentos=ORCAMENTOS, saida_alertas=lambda m: None)
    yield app
    app.fechar()


def _rodar(app, *respostas, pasta=None):
    linhas = []
    kwargs = {"pasta_saida": pasta} if pasta else {}
    Menu(app, entrada=Roteiro(*respostas), saida=linhas.append, **kwargs).executar()
    return linhas


CADASTRAR_NUBANK = ("2", "Conta Nubank", "2.000,00", "Nubank")


def test_cadastrar_conta_bancaria_e_carteira(app):
    linhas = _rodar(app, *CADASTRAR_NUBANK, "2", "Bolso", "50", "", "1")
    assert "Conta bancária 1 cadastrada: Conta Nubank, R$ 2.000,00." in linhas
    assert "Carteira física 2 cadastrada: Bolso, R$ 50,00." in linhas
    assert "1. Conta Nubank: R$ 2.000,00" in linhas and "2. Bolso: R$ 50,00" in linhas


def test_fluxo_de_um_mes_pelo_menu(app):
    linhas = _rodar(
        app, *CADASTRAR_NUBANK,
        "3", "1", "3500", "01/10/2026", "Salário", "",                 # receita
        "4", "1", "1.200,00", "03/10/2026", "2", "Moradia", "Aluguel",  # despesa por Pix
        "5", "10/2026",                                                # lançamentos do mês
        "6", "2", "Aluguel e condomínio",                              # reclassificar
        "10",                                                          # auditoria
    )
    assert "Receita 1 registrada: + R$ 3.500,00." in linhas
    assert "Despesa 2 registrada: - R$ 1.200,00." in linhas
    assert "2. 03/10 - R$ 1.200,00 Moradia - Aluguel" in linhas
    assert "Lançamento 2 agora está em Aluguel e condomínio." in linhas
    assert [l.split(":")[0] for l in linhas if l.startswith("Lancamento")] == [
        "LancamentoRegistrado", "LancamentoRegistrado", "LancamentoReclassificado"]


def test_conciliar_e_lancar_pendencias_pelo_menu(app):
    linhas = _rodar(app, *CADASTRAR_NUBANK,
                    "7", "1", "", "1", "10/2026",   # extrato de exemplo, Nubank, outubro
                    "8",                            # lança as 9 pendências, já classificadas
                    "8")                            # de novo: nada a lançar
    assert "Conciliação: Pendente. 0 conciliados, 9 só no extrato, 0 só no sistema." in linhas
    assert any(l.endswith("-> Tarifas Bancárias (por palavra-chave)") for l in linhas)
    assert any(l.endswith("-> A Classificar (por sem regra)") for l in linhas)
    assert linhas.count("Nada a lançar: concilie um extrato antes (opção 7).") == 1


def test_gerar_relatorio_pelo_menu(app, tmp_path):
    linhas = _rodar(app, *CADASTRAR_NUBANK, "9", "10/2026", pasta=tmp_path)
    assert f"Relatório gerado em: {tmp_path / 'relatorio_2026_10.html'}" in linhas


@pytest.mark.parametrize("respostas, mensagem", [
    (("3", "99", "10", "01/10/2026", "Salário", ""), "Erro: Conta 99 não encontrada."),
    (("3", "abc"), "Erro: digite um número inteiro"),
    (("3", "1", "dez reais"), "Erro: digite um valor como 1.234,56"),
    (("3", "1", "10", "2026-10-01"), "Erro: digite a data como dd/mm/aaaa"),
    (("3", "1", "-10", "01/10/2026", "Salário", ""), "Erro: O valor do lançamento deve ser maior que zero."),
    (("4", "1", "10", "01/10/2026", "9"), "Erro: escolha uma destas opções: 1, 2, 3, 4"),
    (("5", "13/2026"), "Erro: o mês deve estar entre 1 e 12"),
    (("6", "42", "Saúde"), "Erro: Lançamento 42 não encontrado."),
    (("7", "1", "nao_existe.csv", "1", "10/2026"), "Erro: arquivo não encontrado: nao_existe.csv"),
    (("7", "1", "extrato.pdf", "1", "10/2026"), "Erro: Formato de extrato não suportado"),
    (("4", "1", "99999", "01/10/2026", "2", "Lazer", ""), "Erro: Saldo insuficiente"),
    (("99",), "Opção inválida."),
])
def test_erros_viram_mensagens_e_o_menu_continua(app, respostas, mensagem):
    linhas = _rodar(app, *CADASTRAR_NUBANK, *respostas, "1")
    assert any(l.startswith(mensagem) for l in linhas), linhas
    assert linhas[-1] == "Até logo."  # o menu não caiu
    assert "1. Conta Nubank: R$ 2.000,00" in linhas  # e nada mudou na conta


def test_dinheiro_so_sai_da_carteira(app):
    """A regra é do domínio (Strategy da forma de pagamento); o menu só traduz o erro."""
    linhas = _rodar(app, *CADASTRAR_NUBANK, "4", "1", "10", "01/10/2026", "1", "Lazer", "")
    assert any(l.startswith("Erro:") for l in linhas)
    assert app.listar_contas.executar()[0].saldo_atual == Decimal("2000")
