"""Raiz de composição: o ÚNICO lugar que sabe quais classes concretas formam a aplicação.

Uso:
    python -m financeiro.app            # relatório em HTML (padrão)
    python -m financeiro.app csv        # ou: md

Gera o relatório de outubro/2026 a partir de dados/extrato_nubank_2026_10.csv
e grava em saida/.
"""
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from financeiro.cartao import Cartao
from financeiro.categoria import Categoria
from financeiro.conta import ContaBancaria
from financeiro.exportacao import ExportadorCSV, ExportadorHTML, ExportadorMarkdown
from financeiro.fechamento import Fechamento
from financeiro.forma_pagamento import CartaoCredito, CartaoDebito, Pix
from financeiro.importacao.importadores import Banco, CriadorImportador
from financeiro.importacao.leitores import CriadorLeitor
from financeiro.lancamento import ContaRecorrente, Despesa, Investimento, Receita
from financeiro.rendimento import RendimentoPrefixado
from financeiro.servicos import ServicoImportacao

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
EXPORTADORES = {"csv": ExportadorCSV, "html": ExportadorHTML, "md": ExportadorMarkdown}


def montar_aplicacao(formato_relatorio: str = "html") -> ServicoImportacao:
    """Monta o grafo de objetos. Trocar uma peça (ex.: o formato do relatório) é mudar só aqui."""
    if formato_relatorio not in EXPORTADORES:
        raise ValueError(
            f"Formato de relatório desconhecido: '{formato_relatorio}'. "
            f"Use um destes: {', '.join(EXPORTADORES)}."
        )
    return ServicoImportacao(
        criador_leitor=CriadorLeitor(),
        criador_importador=CriadorImportador(),
        exportador=EXPORTADORES[formato_relatorio](),
    )


def executar_demonstracao(pasta_saida: Path, formato_relatorio: str = "html") -> Path:
    """Cenário de outubro/2026 da conta Nubank, conciliado com o extrato de exemplo."""
    servico = montar_aplicacao(formato_relatorio)
    Categoria.limpar_cadastros()
    cat = Categoria.criar_ou_obter

    conta = ContaBancaria(nome="Conta Nubank", instituicao="Nubank", saldo_inicial=Decimal("2000"))
    cartao = Cartao(nome="Nubank Roxinho", limite=Decimal("2000"), dia_fechamento=25, conta_pagamento=conta)

    # Compras de setembro no crédito: só aparecem no extrato de outubro, no pagamento da fatura.
    compras_setembro = [
        Despesa(200, date(2026, 9, 6), conta, CartaoCredito(cartao), cat("Lazer")),
        Despesa(120, date(2026, 9, 14), conta, CartaoCredito(cartao), cat("Alimentação")),
    ]

    outubro = [
        Receita(3500, date(2026, 10, 1), conta, cat("Salário")),
        Despesa(1200, date(2026, 10, 3), conta, Pix(), cat("Moradia"), observacao="Aluguel"),
        ContaRecorrente(Decimal("215.30"), date(2026, 10, 1), 9, 2026, date(2026, 10, 5), conta, Pix(),
                        cat("Moradia"), observacao="Conta de luz"),
        Despesa(Decimal("89.90"), date(2026, 10, 8), conta, CartaoDebito(), cat("Alimentação"),
                observacao="Mercado"),
        Investimento(500, date(2026, 10, 10), conta, cat("Investimentos"), "RDB Nubank",
                     estrategia_rendimento=RendimentoPrefixado(Decimal("0.009"))),
        Despesa(60, date(2026, 10, 18), conta, CartaoCredito(cartao), cat("Lazer"), observacao="Cinema"),
        Receita(150, date(2026, 10, 20), conta, cat("Freelas"), observacao="Freela (Pix compensou no dia seguinte)"),
        Receita(200, date(2026, 10, 30), conta, cat("Vendas"), observacao="Venda que o cliente ainda não pagou"),
    ]
    cartao.fatura(9, 2026).pagar(date(2026, 10, 15))

    fechamento = Fechamento(mes=10, ano=2026)
    for lancamento in outubro:
        fechamento.adicionar_lancamento(lancamento)

    return servico.processar_mes(
        caminho_extrato=RAIZ_PROJETO / "dados" / "extrato_nubank_2026_10.csv",
        banco=Banco.NUBANK,
        conta=conta,
        fechamento=fechamento,
        pasta_saida=pasta_saida,
        lancamentos_anteriores=compras_setembro,
        cartoes=[cartao],
        tolerancia_dias=1,
    )


if __name__ == "__main__":
    formato = sys.argv[1] if len(sys.argv) > 1 else "html"
    caminho = executar_demonstracao(RAIZ_PROJETO / "saida", formato)
    print(f"Relatório gerado em: {caminho}")
