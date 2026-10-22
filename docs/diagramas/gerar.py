"""Gera os diagramas de classes UML do projeto com Graphviz.

Uso (precisa do Graphviz instalado: sudo apt install graphviz):
    python docs/diagramas/gerar.py docs/diagramas

Produz, para cada diagrama, o .dot (fonte) e o .svg (imagem usada no README).
Para mudar um diagrama, edite ESTE arquivo e rode de novo; não edite o .svg à mão.
"""
import subprocess
import sys
from html import escape
from pathlib import Path

SAIDA = Path(sys.argv[1])
# svg é o que o README usa; passe --png para gerar também PNG (útil para conferir)
FORMATOS = ("svg", "png") if "--png" in sys.argv else ("svg",)
SAIDA.mkdir(parents=True, exist_ok=True)

# Cor por área do sistema (mesma cor em todos os diagramas).
CORES = {
    "conta": "#DCEBFA",
    "pagamento": "#DFF3E3",
    "lancamento": "#FFF4D6",
    "cadastro": "#F1E6FA",
    "estrategia": "#FCE4EC",
    "consolidacao": "#ECEFF1",
}


def classe(nome, area, atributos=(), metodos=(), estereotipo=None, abstrata=False, referencia=False):
    """Caixa UML. 'referencia' = classe detalhada em outro diagrama (só o nome, borda tracejada)."""
    cor = CORES[area]
    titulo = escape(nome)
    if abstrata:
        titulo = f"<I>{titulo}</I>"
    cab = f'<FONT POINT-SIZE="9">«{escape(estereotipo)}»</FONT><BR/>' if estereotipo else ""
    linhas = [f'<TR><TD BGCOLOR="{cor}" CELLPADDING="5">{cab}<B>{titulo}</B></TD></TR>']
    if not referencia:
        for bloco in (atributos, metodos):
            if not bloco:
                continue
            conteudo = "<BR ALIGN=\"LEFT\"/>".join(escape(x) + "&#160;&#160;" for x in bloco)
            linhas.append(
                f'<TR><TD ALIGN="LEFT" BALIGN="LEFT" CELLPADDING="5">{conteudo}<BR ALIGN="LEFT"/></TD></TR>'
            )
    estilo = 'STYLE="DASHED"' if referencia else ""
    tabela = f'<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" {estilo} COLOR="#455A64">{"<HR/>".join(linhas)}</TABLE>'
    return f'"{nome}" [label=<{tabela}>];'


# Tipos de relacionamento UML
def heranca(filha, mae):
    return f'"{filha}" -> "{mae}" [arrowhead=empty, arrowsize=1.1];'


def implementa(filha, interface):
    return f'"{filha}" -> "{interface}" [arrowhead=empty, style=dashed, arrowsize=1.1];'


def composicao(todo, parte, mult="", rotulo=""):
    return (f'"{todo}" -> "{parte}" [dir=both, arrowtail=diamond, arrowhead=none, '
            f'headlabel="{mult}", label="{rotulo}"];')


def agregacao(todo, parte, mult="", rotulo=""):
    return (f'"{todo}" -> "{parte}" [dir=both, arrowtail=odiamond, arrowhead=none, '
            f'headlabel="{mult}", label="{rotulo}"];')


def associacao(origem, destino, mult="", rotulo=""):
    return f'"{origem}" -> "{destino}" [arrowhead=vee, headlabel="{mult}", label="{rotulo}"];'


def dependencia(origem, destino, rotulo=""):
    return f'"{origem}" -> "{destino}" [arrowhead=vee, style=dashed, label="{rotulo}"];'


def diagrama(arquivo, titulo, corpo, rankdir="BT", extra="", grupos=""):
    dot = f"""digraph "{titulo}" {{
    graph [rankdir={rankdir}, fontname="Helvetica", fontsize=16, labelloc=t, label="{titulo}",
           bgcolor="white", pad=0.3, nodesep=0.45, ranksep=0.7, splines=spline {extra}];
    node  [shape=plain, fontname="Helvetica", fontsize=10];
    edge  [fontname="Helvetica", fontsize=9, color="#455A64", fontcolor="#37474F",
           labeldistance=2.2, labelangle=35, labelfontsize=10, labelfontcolor="#B71C1C"];
{chr(10).join("    " + linha for linha in corpo)}
{grupos}
}}
"""
    (SAIDA / f"{arquivo}.dot").write_text(dot, encoding="utf-8")
    for fmt in FORMATOS:
        subprocess.run(["dot", f"-T{fmt}", f"-Gdpi=110", str(SAIDA / f"{arquivo}.dot"),
                        "-o", str(SAIDA / f"{arquivo}.{fmt}")], check=True)


# ------------------------------------------------------------------ 1. contas e pagamentos
diagrama("1_contas_e_pagamentos", "1. Contas e formas de pagamento", [
    classe("Conta", "conta", ["+ nome: str", "+ saldo_atual: Decimal"],
           ["+ creditar(valor)", "+ debitar(valor)", "+ transferir(valor, destino)",
            "+ permite_pagamento_eletronico: bool"], abstrata=True),
    classe("CarteiraFisica", "conta"),
    classe("ContaBancaria", "conta", ["+ instituicao: str", "+ agencia: str", "+ numero_conta: str"]),
    heranca("CarteiraFisica", "Conta"),
    heranca("ContaBancaria", "Conta"),

    classe("FormaPagamento", "pagamento", ["+ descricao: str"],
           ["+ validar_conta(conta)", "+ processar(conta, valor, data)"],
           estereotipo="strategy", abstrata=True),
    classe("Dinheiro", "pagamento"),
    classe("Pix", "pagamento"),
    classe("CartaoDebito", "pagamento"),
    classe("Transferencia", "pagamento"),
    classe("CartaoCredito", "pagamento", [], ["+ processar(conta, valor, data)"]),
    *[heranca(f, "FormaPagamento") for f in ("Dinheiro", "Pix", "CartaoDebito", "Transferencia", "CartaoCredito")],

    classe("Cartao", "pagamento", ["+ nome: str", "+ limite: Decimal", "+ dia_fechamento: int",
                                   "+ limite_disponivel: Decimal"],
           ["+ registrar_compra(valor, data): Fatura", "+ fatura(mes, ano): Fatura"]),
    classe("Fatura", "pagamento", ["+ mes: int", "+ ano: int", "+ total: Decimal", "+ paga: bool"],
           ["+ pagar(data)"]),
    associacao("CartaoCredito", "Cartao", "1"),
    associacao("CartaoCredito", "Fatura", "0..1", "fatura da compra"),
    composicao("Cartao", "Fatura", "*"),
    associacao("Cartao", "ContaBancaria", "1", "conta_pagamento"),
    dependencia("FormaPagamento", "Conta", "valida / debita"),
])

# ------------------------------------------------------------------ 2. lançamentos
diagrama("2_lancamentos", "2. Lançamentos e cadastros", [
    classe("Lancamento", "lancamento", ["+ valor: Decimal", "+ data: date", "+ observacao: str"],
           ["# _processar_saldo()", "+ sinal: str", "+ valor_formatado: str"], abstrata=True),
    classe("Receita", "lancamento"),
    classe("Despesa", "lancamento"),
    classe("Investimento", "lancamento",
           ["+ produto: str", "+ data_vencimento: date", "+ saldo_atualizado: Decimal",
            ],
           ["+ saldo_em(data): Decimal", "+ atualizar_rendimento_ate(data)",
            "+ ganho_real(correcao, data): Decimal"]),
    classe("GastoFixo", "lancamento",
           ["+ valor_esperado: Decimal", "+ numero_parcela: int", "+ total_parcelas: int"],
           ["+ diferenca_encargos: Decimal"]),
    classe("ContaRecorrente", "lancamento",
           ["+ data_vencimento: date", "+ mes_competencia: int", "+ ano_competencia: int"],
           ["+ pago_com_atraso: bool", "+ calcular_juros_atraso(estrategia, taxa)"]),
    heranca("Receita", "Lancamento"),
    heranca("Despesa", "Lancamento"),
    heranca("Investimento", "Lancamento"),
    heranca("GastoFixo", "Despesa"),
    heranca("ContaRecorrente", "Despesa"),

    classe("Categoria", "cadastro", ["+ nome: str", "+ descricao: str"],
           ["+ criar(nome)  «static»", "+ criar_ou_obter(nome)  «static»"]),
    classe("Estabelecimento", "cadastro", ["+ nome: str", "+ cnpj: str", "+ telefone: str"]),
    classe("Endereco", "cadastro", ["+ logradouro, numero, bairro", "+ cidade, estado, cep"],
           ["+ formatado: str"]),
    composicao("Estabelecimento", "Endereco", "0..1"),
    associacao("Estabelecimento", "Categoria", "0..1", "categoria_padrao"),

    classe("Conta", "conta", referencia=True),
    classe("FormaPagamento", "pagamento", estereotipo="strategy", referencia=True, abstrata=True),
    classe("EstrategiaRendimento", "estrategia", estereotipo="strategy", referencia=True),
    associacao("Lancamento", "Conta", "1"),
    associacao("Lancamento", "Categoria", "1"),
    agregacao("Despesa", "FormaPagamento", "1"),
    associacao("Despesa", "Estabelecimento", "0..1"),
    agregacao("Investimento", "EstrategiaRendimento", "1"),
])

# ------------------------------------------------------------------ 3. estratégias de cálculo
def quadro(nome, titulo, nos):
    lista = " ".join(f'"{n}";' for n in nos)
    return (f'subgraph cluster_{nome} {{ label="{titulo}"; fontsize=12; style="rounded,dashed"; '
            f'color="#B0BEC5"; fontcolor="#546E7A"; {lista} }}')


grupos3 = "\n".join([
    quadro("juros", "Juros", ["EstrategiaJuros", "JurosSimples", "JurosCompostos"]),
    quadro("rend", "Rendimento", ["EstrategiaRendimento", "SemRendimento", "RendimentoTaxaFixa",
                                  "RendimentoPoupanca", "RendimentoPrefixado", "RendimentoPosfixado"]),
    quadro("corr", "Correção monetária", ["CorrecaoMonetaria", "CorrecaoIndiceAcumulado", "CorrecaoSelic"]),
    '{ rank=same; "Investimento"; "ContaRecorrente"; }',
])

diagrama("3_estrategias", "3. Estratégias de cálculo (Strategy)", [
    classe("EstrategiaJuros", "estrategia", [],
           ["+ calcular_montante(capital, taxa, periodos)", "+ calcular_juros(capital, taxa, periodos)",
            "# _montante_bruto(...)"], estereotipo="interface"),
    classe("JurosSimples", "estrategia", [], ["M = C × (1 + i × n)"]),
    classe("JurosCompostos", "estrategia", [], ["M = C × (1 + i)ⁿ"]),
    implementa("JurosSimples", "EstrategiaJuros"),
    implementa("JurosCompostos", "EstrategiaJuros"),

    classe("EstrategiaRendimento", "estrategia", ["+ descricao: str"],
           ["+ calcular_saldo(valor, meses)", "+ calcular_rendimento(valor, meses)"],
           estereotipo="interface"),
    classe("SemRendimento", "estrategia"),
    classe("RendimentoTaxaFixa", "estrategia", ["+ taxa_mensal: Decimal"], abstrata=True),
    classe("RendimentoPoupanca", "estrategia", ["taxa padrão 0,5% a.m."]),
    classe("RendimentoPrefixado", "estrategia"),
    classe("RendimentoPosfixado", "estrategia",
           ["+ percentual_do_indice: Decimal", "+ taxas_mensais_indice: list"]),
    implementa("SemRendimento", "EstrategiaRendimento"),
    implementa("RendimentoTaxaFixa", "EstrategiaRendimento"),
    implementa("RendimentoPosfixado", "EstrategiaRendimento"),
    heranca("RendimentoPoupanca", "RendimentoTaxaFixa"),
    heranca("RendimentoPrefixado", "RendimentoTaxaFixa"),
    # setas escritas "de baixo para cima" para o Graphviz pôr o usuário acima do que ele usa
    '"EstrategiaJuros" -> "RendimentoTaxaFixa" [dir=both, arrowhead=odiamond, arrowtail=none, '
    'taillabel="1", label="reaproveita por\\ncomposição"];',

    classe("CorrecaoMonetaria", "estrategia", ["+ nome_indice: str", "+ variacoes_mensais: list"],
           ["+ corrigir(valor, meses)", "+ percentual_acumulado(meses)"], estereotipo="interface"),
    classe("CorrecaoIndiceAcumulado", "estrategia", ["IPCA, INPC, IGP-M = instâncias"],
           ["fator = Π (1 + vᵢ)"]),
    classe("CorrecaoSelic", "estrategia", [], ["fator = 1 + Σ sᵢ + 1%"]),
    implementa("CorrecaoIndiceAcumulado", "CorrecaoMonetaria"),
    implementa("CorrecaoSelic", "CorrecaoMonetaria"),

    classe("Investimento", "lancamento", referencia=True),
    classe("ContaRecorrente", "lancamento", referencia=True),
    '"EstrategiaRendimento" -> "Investimento" [dir=both, arrowhead=odiamond, arrowtail=none, taillabel="1", label="atributo"];',
    '"CorrecaoMonetaria" -> "Investimento" [dir=back, arrowtail=vee, style=dashed, label="parâmetro"];',
    '"EstrategiaJuros" -> "ContaRecorrente" [dir=back, arrowtail=vee, style=dashed, label="parâmetro"];',
], rankdir="BT", grupos=grupos3)

# ------------------------------------------------------------------ 4. consolidação
diagrama("4_consolidacao", "4. Fechamento, conciliação e relatório", [
    classe("Fechamento", "consolidacao", ["+ mes: int", "+ ano: int"],
           ["+ adicionar_lancamento(l)", "+ total_receitas / total_despesas", "+ resultado_liquido",
            "+ taxa_poupanca_percentual", "+ patrimonio_investido_total"]),
    classe("ConciliadorBancario", "consolidacao", [],
           ["+ carregar_extrato(itens)", "+ sincronizar_lancamentos(lancamentos)", "+ conciliar(): dict",
            "+ gerar_lancamento_sugerido(item, categoria)"]),
    classe("ItemExtrato", "consolidacao",
           ["+ id_transacao: str", "+ data: date", "+ valor: Decimal", "+ descricao_bruta: str"],
           estereotipo="dataclass"),
    classe("RelatorioExtrato", "consolidacao", [],
           ["+ gastos_por_categoria()", "+ dados_graficos()", "+ gerar_extrato_texto(): str"]),
    classe("Lancamento", "lancamento", referencia=True, abstrata=True),
    classe("ContaBancaria", "conta", referencia=True),
    agregacao("Fechamento", "Lancamento", "*"),
    agregacao("ConciliadorBancario", "Lancamento", "*"),
    agregacao("ConciliadorBancario", "ItemExtrato", "*"),
    associacao("ConciliadorBancario", "ContaBancaria", "1"),
    associacao("RelatorioExtrato", "Fechamento", "1"),
    associacao("RelatorioExtrato", "ConciliadorBancario", "0..1"),
], rankdir="LR")

# ------------------------------------------------------------------ legenda
ESTILOS = [
    ("Herança", "filha → mãe", 'arrowhead=empty, arrowsize=1.1'),
    ("Implementa interface", "classe → interface", 'arrowhead=empty, style=dashed, arrowsize=1.1'),
    ("Composição", "◆ no todo; a parte não existe sem ele", 'dir=both, arrowtail=diamond, arrowhead=none'),
    ("Agregação", "◇ no todo; a parte existe sozinha", 'dir=both, arrowtail=odiamond, arrowhead=none'),
    ("Associação", "guarda uma referência", 'arrowhead=vee'),
    ("Dependência", "usa só durante o método (parâmetro)", 'arrowhead=vee, style=dashed'),
]
linhas_dot = []
for k, (nome, explicacao, estilo) in enumerate(ESTILOS):
    linhas_dot += [
        f'"a{k}" [shape=box, style="rounded", width=0.35, height=0.25, label="", color="#90A4AE"];',
        f'"b{k}" [shape=box, style="rounded", width=0.35, height=0.25, label="", color="#90A4AE"];',
        f'"t{k}" [shape=plaintext, label=<<B>{nome}</B><BR ALIGN="LEFT"/><FONT POINT-SIZE="9" COLOR="#546E7A">{escape(explicacao)}</FONT><BR ALIGN="LEFT"/>>];',
        f'{{ rank=same; "a{k}"; "b{k}"; "t{k}"; }}',
        f'"a{k}" -> "b{k}" [{estilo}, minlen=3];',
        f'"b{k}" -> "t{k}" [style=invis];',
    ]
    if k:
        linhas_dot.append(f'"a{k-1}" -> "a{k}" [style=invis];')

legenda = "digraph Legenda {\n" + \
    '    graph [rankdir=TB, fontname="Helvetica", bgcolor="white", pad=0.25, nodesep=0.3, ranksep=0.18, label="Legenda", labelloc=t, fontsize=14];\n' + \
    '    node [fontname="Helvetica", fontsize=10];\n    edge [color="#455A64"];\n' + \
    "\n".join("    " + l for l in linhas_dot) + "\n}\n"
(SAIDA / "0_legenda.dot").write_text(legenda, encoding="utf-8")
for fmt in FORMATOS:
    subprocess.run(["dot", f"-T{fmt}", "-Gdpi=110", str(SAIDA / "0_legenda.dot"), "-o", str(SAIDA / f"0_legenda.{fmt}")], check=True)

print("ok", sorted(p.name for p in SAIDA.iterdir()))
