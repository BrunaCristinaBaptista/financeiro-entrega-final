"""Ponto de entrada: um cenário fixo de outubro/2026 que mostra os dados sobrevivendo entre execuções.

    python main.py                          # SQLite em financeiro.db, relatório HTML em saida/
    python main.py                          # rode de novo: os dados já estão no banco
    python main.py --lancar-pendencias      # lança o que só estava no extrato ("A Classificar")
    python main.py --armazenamento memoria  # nada é guardado: toda execução começa do zero
    python main.py --formato md             # relatório em Markdown (ou csv)

Este arquivo fica fora das camadas e só chama casos de uso; quem escolhe as peças
concretas é a raiz de composição (financeiro/composicao.py).
"""
import argparse
from datetime import date
from decimal import Decimal
from pathlib import Path

from financeiro.composicao import ARMAZENAMENTOS, EXPORTADORES, Aplicacao, montar_aplicacao
from financeiro.dominio.extrato import Banco
from financeiro.dominio.forma_pagamento import CartaoDebito, Pix
from financeiro.dominio.rendimento import RendimentoPrefixado

RAIZ = Path(__file__).resolve().parent
EXTRATO = RAIZ / "dados" / "extrato_nubank_2026_10.csv"
INICIO, FIM = date(2026, 10, 1), date(2026, 10, 31)


def cadastrar_cenario(app: Aplicacao) -> int:
    """Conta Nubank com os lançamentos de outubro/2026. Devolve o id da conta."""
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


def executar(armazenamento: str, caminho_banco: str, formato: str, pasta_saida: Path, lancar_pendencias: bool) -> None:
    app = montar_aplicacao(armazenamento, caminho_banco, formato)
    try:
        contas = app.listar_contas.executar()
        if contas:
            conta_id = contas[0].id
            print(f"Dados encontrados no banco ({caminho_banco}): nada foi cadastrado de novo.")
        else:
            conta_id = cadastrar_cenario(app)
            print("Banco vazio: cenário de outubro/2026 cadastrado.")

        for conta in app.listar_contas.executar():
            print(f"  Conta {conta.id} - {conta.nome}: saldo {conta.saldo_formatado}")

        resultado = app.conciliar_extrato.executar(EXTRATO, Banco.NUBANK, conta_id, INICIO, FIM, tolerancia_dias=1)
        print(f"\nConciliação com {EXTRATO.name}: {resultado.status.value}")
        print(f"  Conciliados: {len(resultado.conciliados)}")
        print(f"  No extrato, mas não lançados: {len(resultado.pendentes_no_extrato)}")
        for item in resultado.pendentes_no_extrato:
            print(f"    - {item.data:%d/%m} {item.descricao_bruta} ({item.valor})")
        print(f"  Lançados, mas não encontrados no extrato: {len(resultado.pendentes_no_sistema)}")
        for movimento in resultado.pendentes_no_sistema:
            print(f"    - {movimento.data_movimento_bancario:%d/%m} {movimento.descricao} ({movimento.sinal}{movimento.valor})")

        if lancar_pendencias and resultado.pendentes_no_extrato:
            lancados = app.lancar_pendencias_do_extrato.executar(conta_id, resultado.pendentes_no_extrato)
            print(f"\n{len(lancados)} movimentos do extrato lançados como 'A Classificar'.")
            resultado = app.conciliar_extrato.executar(EXTRATO, Banco.NUBANK, conta_id, INICIO, FIM, tolerancia_dias=1)
            print(f"Nova conciliação: {resultado.status.value} ({len(resultado.conciliados)} conciliados)")

        caminho = app.gerar_relatorio_mensal.executar(10, 2026, pasta_saida, resultado)
        print(f"\nRelatório gerado em: {caminho}")
    finally:
        app.fechar()


def main() -> None:
    parser = argparse.ArgumentParser(description="Sistema de Controle Financeiro Pessoal (POO II)")
    parser.add_argument("--armazenamento", choices=ARMAZENAMENTOS, default="sqlite")
    parser.add_argument("--banco", default=str(RAIZ / "financeiro.db"), help="arquivo do SQLite")
    parser.add_argument("--formato", choices=sorted(EXPORTADORES), default="html", help="formato do relatório")
    parser.add_argument("--saida", default=str(RAIZ / "saida"), help="pasta do relatório")
    parser.add_argument("--lancar-pendencias", action="store_true",
                        help="lança no sistema o que só estava no extrato")
    args = parser.parse_args()
    caminho_banco = args.banco if args.armazenamento == "sqlite" else "(memória)"
    executar(args.armazenamento, caminho_banco, args.formato, Path(args.saida), args.lancar_pendencias)


if __name__ == "__main__":
    main()
