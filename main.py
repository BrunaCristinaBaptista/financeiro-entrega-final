"""Ponto de partida do programa: `python main.py` roda o sistema.

    python main.py                              cenário de outubro/2026, SQLite em financeiro.db
    python main.py                              rode de novo: os dados (e a auditoria) já estão no banco
    python main.py --lancar-pendencias          lança o que só estava no extrato, já classificado
    python main.py --cenario falha-no-alerta    uma reação que falha (banco em memória)
    python main.py menu                         menu de terminal, sobre o mesmo financeiro.db
    python main.py --armazenamento memoria      nada é guardado: toda execução começa do zero
    python main.py --help                       todas as opções

Este arquivo lê os argumentos, pede o sistema montado à raiz de composição e o
entrega a um cenário ou ao menu. Não tem regra de negócio e não conhece a
infraestrutura.
"""
import argparse
from pathlib import Path
from typing import Callable, List, Optional

from financeiro.composicao import ARMAZENAMENTOS, EXPORTADORES, montar_aplicacao
from financeiro.entrada.cenario import CENARIOS, ORCAMENTOS, OpcoesDoCenario
from financeiro.entrada.menu import Menu

RAIZ = Path(__file__).resolve().parent


def main(
    argv: Optional[List[str]] = None,
    entrada: Callable[[str], str] = input,
    saida: Callable[[str], None] = print,
) -> None:
    parser = argparse.ArgumentParser(description="Sistema de Controle Financeiro Pessoal (POO II)")
    parser.add_argument("modo", nargs="?", choices=["cenario", "menu"], default="cenario",
                        help="o que executar (padrão: cenario)")
    parser.add_argument("--cenario", choices=sorted(CENARIOS), default="outubro")
    parser.add_argument("--armazenamento", choices=ARMAZENAMENTOS, default="sqlite")
    parser.add_argument("--banco", default=str(RAIZ / "financeiro.db"), help="arquivo do SQLite")
    parser.add_argument("--formato", choices=sorted(EXPORTADORES), default="html", help="formato do relatório")
    parser.add_argument("--saida", default=str(RAIZ / "saida"), help="pasta do relatório")
    parser.add_argument("--lancar-pendencias", action="store_true",
                        help="lança no sistema o que só estava no extrato")
    args = parser.parse_args(argv)

    cenario = CENARIOS[args.cenario] if args.modo == "cenario" else None
    usa_banco_proprio = cenario is not None and cenario.banco_proprio
    caminho_banco = ":memory:" if usa_banco_proprio else args.banco
    rotulo = caminho_banco if args.armazenamento == "sqlite" and not usa_banco_proprio else "(memória)"

    app = montar_aplicacao(
        args.armazenamento, caminho_banco, args.formato,
        orcamentos=ORCAMENTOS,
        notificador=cenario.notificador() if cenario and cenario.notificador else None,
        saida_alertas=saida,
    )
    try:
        if cenario is None:
            saida(f"Banco: {rotulo}")
            Menu(app, entrada, saida, Path(args.saida)).executar()
        else:
            cenario.executar(app, saida, OpcoesDoCenario(Path(args.saida), args.lancar_pendencias, rotulo))
    finally:
        app.fechar()


if __name__ == "__main__":
    main()
