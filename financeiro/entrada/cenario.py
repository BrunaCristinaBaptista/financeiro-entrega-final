"""Cenários com dados fixos: histórias que mostram o sistema funcionando de fora para dentro.

Um cenário recebe o sistema PRONTO (quem monta é o main.py) e escreve por uma
função `saida` (por padrão, print), para o teste poder conferir o que seria impresso.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable, Dict

from financeiro.aplicacao.portas import Notificador
from financeiro.composicao import Aplicacao
from financeiro.dominio.conciliador import descricao_de_origem
from financeiro.dominio.extrato import Banco
from financeiro.dominio.forma_pagamento import CartaoDebito, Pix
from financeiro.dominio.rendimento import RendimentoPrefixado

Saida = Callable[[str], None]

RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]
EXTRATO_OUTUBRO = RAIZ_DO_PROJETO / "dados" / "extrato_nubank_2026_10.csv"
INICIO, FIM = date(2026, 10, 1), date(2026, 10, 31)

# Os orçamentos da pessoa: {categoria: limite mensal}. São configuração, não dados guardados
# (ver "O que não está persistido" no README).
ORCAMENTOS: Dict[str, Decimal] = {"Moradia": Decimal("1400"), "Alimentação": Decimal("600")}


def cadastrar_outubro(app: Aplicacao) -> int:
    """Conta Nubank com os lançamentos de outubro/2026. Devolve o id da conta.

    A conta de luz faz a Moradia passar de R$ 1.400: o alerta de orçamento dispara.
    """
    conta = app.cadastrar_conta.executar("Conta Nubank", Decimal("2000"), instituicao="Nubank")
    receita, despesa = app.registrar_receita.executar, app.registrar_despesa.executar
    receita(conta.id, Decimal("3500"), date(2026, 10, 1), "Salário")
    despesa(conta.id, Decimal("1200"), date(2026, 10, 3), Pix(), "Moradia", observacao="Aluguel")
    despesa(conta.id, Decimal("215.30"), date(2026, 10, 5), Pix(), "Moradia", observacao="Conta de luz")
    despesa(conta.id, Decimal("89.90"), date(2026, 10, 8), CartaoDebito(), "Alimentação", observacao="Mercado")
    app.aplicar_investimento.executar(conta.id, Decimal("500"), date(2026, 10, 10), "RDB Nubank",
                                      estrategia_rendimento=RendimentoPrefixado(Decimal("0.009")))
    receita(conta.id, Decimal("150"), date(2026, 10, 20), "Freelas", observacao="Freela (Pix compensou no dia seguinte)")
    receita(conta.id, Decimal("200"), date(2026, 10, 30), "Vendas", observacao="Venda que o cliente ainda não pagou")
    return conta.id


@dataclass
class OpcoesDoCenario:
    pasta_saida: Path = field(default_factory=lambda: RAIZ_DO_PROJETO / "saida")
    lancar_pendencias: bool = False
    rotulo_do_banco: str = "(memória)"


def cenario_outubro(app: Aplicacao, saida: Saida = print, opcoes: OpcoesDoCenario | None = None) -> None:
    """O mês inteiro: cadastro (só na primeira vez), conciliação, pendências, relatório e auditoria."""
    opcoes = opcoes or OpcoesDoCenario()
    saida("== Cenário: outubro/2026 ==")
    contas = app.listar_contas.executar()
    if contas:
        conta_id = contas[0].id
        saida(f"Dados encontrados no banco ({opcoes.rotulo_do_banco}): nada foi cadastrado de novo.")
    else:
        saida("Banco vazio: cadastrando o cenário de outubro/2026.")
        conta_id = cadastrar_outubro(app)

    for conta in app.listar_contas.executar():
        saida(f"  Conta {conta.id} - {conta.nome}: saldo {conta.saldo_formatado}")

    resultado = app.conciliar_extrato.executar(EXTRATO_OUTUBRO, Banco.NUBANK, conta_id, INICIO, FIM, tolerancia_dias=1)
    saida(f"\nConciliação com {EXTRATO_OUTUBRO.name}: {resultado.status.value}")
    saida(f"  Conciliados: {len(resultado.conciliados)}")
    saida(f"  No extrato, mas não lançados: {len(resultado.pendentes_no_extrato)}")
    for item in resultado.pendentes_no_extrato:
        saida(f"    - {item.data:%d/%m} {item.descricao_bruta} ({item.valor})")
    saida(f"  Lançados, mas não encontrados no extrato: {len(resultado.pendentes_no_sistema)}")
    for movimento in resultado.pendentes_no_sistema:
        saida(f"    - {movimento.data_movimento_bancario:%d/%m} {movimento.descricao} "
              f"({movimento.sinal}{movimento.valor})")

    if opcoes.lancar_pendencias and resultado.pendentes_no_extrato:
        lancadas = app.lancar_pendencias_do_extrato.executar(conta_id, resultado.pendentes_no_extrato)
        saida(f"\n{len(lancadas)} movimentos do extrato lançados no sistema:")
        for pendencia in lancadas:
            saida(f"    - {descricao_de_origem(pendencia.lancamento)} -> {pendencia.lancamento.categoria.nome} "
                  f"(por {pendencia.classificacao.regra})")
        resultado = app.conciliar_extrato.executar(EXTRATO_OUTUBRO, Banco.NUBANK, conta_id, INICIO, FIM,
                                                   tolerancia_dias=1)
        saida(f"Nova conciliação: {resultado.status.value} ({len(resultado.conciliados)} conciliados)")

    caminho = app.gerar_relatorio_mensal.executar(10, 2026, opcoes.pasta_saida, resultado)
    saida(f"\nRelatório gerado em: {caminho}")
    mostrar_auditoria(app, saida)


class CanalDeAlertasForaDoAr(Notificador):
    """Simula o canal de alertas indisponível (um servidor de e-mail fora do ar, por exemplo)."""

    def notificar(self, mensagem: str) -> None:
        raise ConnectionError("canal de alertas indisponível")


def cenario_falha_no_alerta(app: Aplicacao, saida: Saida = print, opcoes: OpcoesDoCenario | None = None) -> None:
    """A despesa que estoura o orçamento é registrada, mas o alerta falha.

    O main.py monta este cenário com o CanalDeAlertasForaDoAr. O que se quer ver:
    a despesa fica guardada, o saldo muda, a auditoria registra o lançamento E a
    falha, e quem registrou a despesa não recebe um erro.
    """
    saida("== Cenário: o alerta de orçamento falha ==")
    conta = app.cadastrar_conta.executar("Conta Nubank", Decimal("2000"), instituicao="Nubank")
    app.registrar_despesa.executar(conta.id, Decimal("1200"), date(2026, 10, 3), Pix(), "Moradia",
                                   observacao="Aluguel")
    despesa = app.registrar_despesa.executar(conta.id, Decimal("215.30"), date(2026, 10, 5), Pix(), "Moradia",
                                             observacao="Conta de luz")
    saida(f"Conta de luz registrada: lançamento {despesa.id} (Moradia passou de R$ 1.400,00).")
    saida(f"Saldo depois: {app.listar_contas.executar()[0].saldo_formatado}")
    mostrar_auditoria(app, saida)


def mostrar_auditoria(app: Aplicacao, saida: Saida, ultimas: int = 12) -> None:
    """As últimas linhas da trilha (no SQLite ela cresce a cada execução: é persistida)."""
    linhas = app.listar_auditoria.executar()
    saida(f"\nAuditoria ({len(linhas)} linhas guardadas; as últimas {min(ultimas, len(linhas))}):")
    for linha in linhas[-ultimas:]:
        saida(f"  {linha}")


@dataclass(frozen=True)
class Cenario:
    """Um cenário e o que ele precisa da montagem."""

    executar: Callable[[Aplicacao, Saida, OpcoesDoCenario], None]
    descricao: str
    # Quando o cenário precisa de um canal de alertas especial (a falha), ele vem daqui.
    notificador: Callable[[], Notificador] | None = None
    # True: roda num banco em memória, para não misturar a simulação com os dados guardados.
    banco_proprio: bool = False


CENARIOS: Dict[str, Cenario] = {
    "outubro": Cenario(cenario_outubro, "o mês de outubro/2026, do cadastro ao relatório"),
    "falha-no-alerta": Cenario(cenario_falha_no_alerta, "uma reação que falha: o canal de alertas fora do ar",
                               notificador=CanalDeAlertasForaDoAr, banco_proprio=True),
}
