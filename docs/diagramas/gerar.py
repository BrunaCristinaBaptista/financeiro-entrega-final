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
    "importacao": "#E0F2F1",
    "exportacao": "#FFF3E0",
    "servico": "#E8EAF6",
    "repositorio": "#E3F2FD",
    "evento": "#FFEBEE",
    "entrada": "#F9FBE7",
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
           bgcolor="white", pad=0.2, nodesep=0.3, ranksep=0.55, splines=spline {extra}];
    node  [shape=plain, fontname="Helvetica", fontsize=10];
    edge  [fontname="Helvetica", fontsize=9, color="#455A64", fontcolor="#37474F",
           labeldistance=2.2, labelangle=35, labelfontsize=10, labelfontcolor="#B71C1C"];
{chr(10).join("    " + linha for linha in corpo)}
{grupos}
}}
"""
    (SAIDA / f"{arquivo}.dot").write_text(dot, encoding="utf-8")
    renderizar(arquivo)


def renderizar(arquivo):
    for fmt in FORMATOS:
        # o SVG sai no tamanho real (72 pt por polegada); só o PNG de conferência é ampliado
        resolucao = ["-Gdpi=110"] if fmt == "png" else []
        subprocess.run(["dot", f"-T{fmt}", *resolucao, str(SAIDA / f"{arquivo}.dot"),
                        "-o", str(SAIDA / f"{arquivo}.{fmt}")], check=True)


# ------------------------------------------------------------------ 1. contas, cartão e fatura
diagrama("1_contas_cartao", "1. Contas, cartão e fatura", [
    classe("Conta", "conta", ["+ nome: str", "+ saldo_atual: Decimal"],
           ["+ creditar(valor)", "+ debitar(valor)", "+ transferir(valor, destino)",
            "+ permite_pagamento_eletronico: bool"], abstrata=True),
    classe("CarteiraFisica", "conta"),
    classe("ContaBancaria", "conta", ["+ instituicao: str", "+ agencia: str", "+ numero_conta: str"]),
    heranca("CarteiraFisica", "Conta"),
    heranca("ContaBancaria", "Conta"),
    classe("Cartao", "pagamento", ["+ nome: str", "+ limite: Decimal", "+ dia_fechamento: int",
                                   "+ limite_disponivel: Decimal"],
           ["+ registrar_compra(valor, data): Fatura", "+ fatura(mes, ano): Fatura"]),
    classe("Fatura", "pagamento", ["+ mes: int", "+ ano: int", "+ total: Decimal", "+ paga: bool"],
           ["+ pagar(data)"]),
    associacao("Cartao", "ContaBancaria", "1", "conta_pagamento"),
    composicao("Cartao", "Fatura", "*"),
])

# ------------------------------------------------------------------ 2. formas de pagamento
diagrama("2_formas_pagamento", "2. Formas de pagamento (Strategy)", [
    classe("FormaPagamento", "pagamento", ["+ descricao: str"],
           ["+ validar_conta(conta)", "+ processar(conta, valor, data)"],
           estereotipo="strategy", abstrata=True),
    classe("Dinheiro", "pagamento"),
    classe("Pix", "pagamento"),
    classe("CartaoDebito", "pagamento"),
    classe("Transferencia", "pagamento"),
    classe("CartaoCredito", "pagamento", [], ["+ processar(conta, valor, data)"]),
    *[heranca(f, "FormaPagamento") for f in ("Dinheiro", "Pix", "CartaoDebito", "Transferencia", "CartaoCredito")],
    classe("Conta", "conta", referencia=True, abstrata=True),
    classe("Cartao", "pagamento", referencia=True),
    classe("Fatura", "pagamento", referencia=True),
    dependencia("FormaPagamento", "Conta", "valida / debita"),
    '{ rank=same; "FormaPagamento"; "Conta"; }',
    associacao("CartaoCredito", "Cartao", "1"),
    associacao("CartaoCredito", "Fatura", "0..1", "fatura da\\ncompra"),
    # Dinheiro, Pix, Débito e Transferência só mudam a validação: ficam numa linha só
    '{ rank=same; "Dinheiro"; "Pix"; "CartaoDebito"; "Transferencia"; "CartaoCredito"; }',
], extra=", nodesep=0.2")

# ------------------------------------------------------------------ 3. lançamentos
diagrama("3_lancamentos", "3. Lançamentos", [
    classe("Lancamento", "lancamento", ["+ valor: Decimal", "+ data: date", "+ observacao: str"],
           ["# _processar_saldo()", "+ sinal: str", "+ valor_formatado: str"], abstrata=True),
    classe("Receita", "lancamento"),
    classe("Despesa", "lancamento"),
    classe("Investimento", "lancamento",
           ["+ produto: str", "+ data_vencimento: date", "+ saldo_atualizado: Decimal"],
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
    classe("Conta", "conta", referencia=True, abstrata=True),
    classe("Categoria", "cadastro", referencia=True),
    classe("FormaPagamento", "pagamento", estereotipo="strategy", referencia=True, abstrata=True),
    classe("Estabelecimento", "cadastro", referencia=True),
    classe("EstrategiaRendimento", "estrategia", estereotipo="strategy", referencia=True),
    associacao("Lancamento", "Conta", "1"),
    associacao("Lancamento", "Categoria", "1"),
    agregacao("Despesa", "FormaPagamento", "1"),
    associacao("Despesa", "Estabelecimento", "0..1"),
    agregacao("Investimento", "EstrategiaRendimento", "1"),
])

# ------------------------------------------------------------------ 4. cadastros
diagrama("4_cadastros", "4. Cadastros", [
    classe("Categoria", "cadastro", ["+ nome: str", "+ descricao: str"],
           ["+ criar(nome)  «static»", "+ criar_ou_obter(nome)  «static»"]),
    classe("Estabelecimento", "cadastro", ["+ nome: str", "+ cnpj: str", "+ telefone: str"],
           ["+ cnpj_formatado: str", "+ telefone_formatado: str"]),
    classe("Endereco", "cadastro", ["+ logradouro: str", "+ numero: str", "+ bairro: str",
                                   "+ cidade: str", "+ estado: str", "+ complemento: str", "+ cep: str"],
           ["+ formatado: str"]),
    composicao("Estabelecimento", "Endereco", "0..1"),
    associacao("Estabelecimento", "Categoria", "0..1", "categoria_padrao"),
], rankdir="LR")

# ------------------------------------------------------------------ 5. rendimento
diagrama("5_rendimento", "5. Rendimento (Strategy)", [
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
    classe("Investimento", "lancamento", referencia=True),
    classe("EstrategiaJuros", "estrategia", estereotipo="interface", referencia=True),
    # setas escritas "de baixo para cima" para o usuário ficar acima do que ele usa
    '"EstrategiaRendimento" -> "Investimento" [dir=both, arrowhead=odiamond, arrowtail=none, taillabel="1", label="atributo"];',
    '"EstrategiaJuros" -> "RendimentoTaxaFixa" [dir=both, arrowhead=odiamond, arrowtail=none, '
    'taillabel="1", label="reaproveita por\\ncomposição"];',
])

# ------------------------------------------------------------------ 6. juros
diagrama("6_juros", "6. Juros (Strategy)", [
    classe("EstrategiaJuros", "estrategia", [],
           ["+ calcular_montante(capital, taxa, periodos)", "+ calcular_juros(capital, taxa, periodos)",
            "# _montante_bruto(...)"], estereotipo="interface"),
    classe("JurosSimples", "estrategia", [], ["M = C × (1 + i × n)"]),
    classe("JurosCompostos", "estrategia", [], ["M = C × (1 + i)ⁿ"]),
    implementa("JurosSimples", "EstrategiaJuros"),
    implementa("JurosCompostos", "EstrategiaJuros"),
    classe("ContaRecorrente", "lancamento", referencia=True),
    classe("RendimentoTaxaFixa", "estrategia", referencia=True, abstrata=True),
    '"EstrategiaJuros" -> "ContaRecorrente" [dir=back, arrowtail=vee, style=dashed, label="parâmetro"];',
    '"EstrategiaJuros" -> "RendimentoTaxaFixa" [dir=both, arrowhead=odiamond, arrowtail=none, taillabel="1", label="composição"];',
])

# ------------------------------------------------------------------ 7. correção monetária
diagrama("7_correcao_monetaria", "7. Correção monetária (Strategy)", [
    classe("CorrecaoMonetaria", "estrategia", ["+ nome_indice: str", "+ variacoes_mensais: list"],
           ["+ corrigir(valor, meses)", "+ percentual_acumulado(meses)"], estereotipo="interface"),
    classe("CorrecaoIndiceAcumulado", "estrategia", ["IPCA, INPC, IGP-M = instâncias"],
           ["fator = Π (1 + vᵢ)"]),
    classe("CorrecaoSelic", "estrategia", [], ["fator = 1 + Σ sᵢ + 1%"]),
    implementa("CorrecaoIndiceAcumulado", "CorrecaoMonetaria"),
    implementa("CorrecaoSelic", "CorrecaoMonetaria"),
    classe("Investimento", "lancamento", referencia=True),
    '"CorrecaoMonetaria" -> "Investimento" [dir=back, arrowtail=vee, style=dashed, label="parâmetro\\nem ganho_real()"];',
])

# ------------------------------------------------------------------ 8. consolidação
diagrama("8_consolidacao", "8. Fechamento, conciliação e relatório", [
    classe("Fechamento", "consolidacao", ["+ mes: int", "+ ano: int"],
           ["+ adicionar_lancamento(l)", "+ lancamentos: list", "+ total_receitas / total_despesas",
            "+ resultado_liquido"]),
    classe("ConciliadorBancario", "consolidacao", ["+ tolerancia_dias: int"],
           ["+ carregar_extrato(itens)", "+ sincronizar_lancamentos(lancamentos)",
            "+ sincronizar_faturas(cartoes)", "+ conciliar(): ResultadoConciliacao"]),
    classe("ResultadoConciliacao", "consolidacao",
           ["+ pendentes_no_extrato: list", "+ pendentes_no_sistema: list"],
           ["+ status: StatusConciliacao", "+ total_pendencias: int"]),
    classe("ParConciliado", "consolidacao", [], ["+ dias_de_diferenca: int"], estereotipo="dataclass"),
    classe("MovimentoBancario", "consolidacao",
           ["+ valor", "+ sinal", "+ data_movimento_bancario", "+ descricao"], estereotipo="protocol"),
    classe("ItemExtrato", "consolidacao",
           ["+ id_transacao: str", "+ data: date", "+ valor: Decimal", "+ descricao_bruta: str"],
           estereotipo="dataclass"),
    classe("RelatorioExtrato", "consolidacao", [],
           ["+ gastos_por_categoria()", "+ movimentacoes_nao_contabilizadas()",
            "+ lancamentos_nao_encontrados_no_banco()", "+ gerar_extrato_texto(): str"]),
    classe("Lancamento", "lancamento", referencia=True, abstrata=True),
    classe("Fatura", "pagamento", referencia=True),
    classe("ContaBancaria", "conta", referencia=True),
    implementa("Lancamento", "MovimentoBancario"),
    implementa("Fatura", "MovimentoBancario"),
    agregacao("Fechamento", "Lancamento", "*"),
    agregacao("ConciliadorBancario", "MovimentoBancario", "*"),
    agregacao("ConciliadorBancario", "ItemExtrato", "*"),
    associacao("ConciliadorBancario", "ContaBancaria", "1"),
    dependencia("ConciliadorBancario", "ResultadoConciliacao", "cria"),
    composicao("ResultadoConciliacao", "ParConciliado", "*", "conciliados"),
    associacao("RelatorioExtrato", "Fechamento", "1"),
    associacao("RelatorioExtrato", "ResultadoConciliacao", "0..1"),
], rankdir="TB", extra=", nodesep=0.2")

# ------------------------------------------------------------------ 9. leitores
diagrama("9_leitores", "9. Leitores de extrato (Simple Factory)", [
    classe("FabricaLeitor", "importacao", [], ["+ criar_para(caminho): Leitor"], estereotipo="protocol · aplicação"),
    classe("Leitor", "importacao", ["+ formato: str"], ["+ ler(caminho): list[dict]"], estereotipo="interface · aplicação"),
    classe("CriadorLeitor", "importacao", [], ["+ criar_para(caminho): Leitor"], estereotipo="factory"),
    classe("LeitorCSV", "importacao"),
    classe("LeitorJSON", "importacao"),
    classe("LeitorOFX", "importacao"),
    implementa("CriadorLeitor", "FabricaLeitor"),
    implementa("LeitorCSV", "Leitor"),
    implementa("LeitorJSON", "Leitor"),
    implementa("LeitorOFX", "Leitor"),
    dependencia("CriadorLeitor", "Leitor", "cria pela\\nextensão"),
    '{ rank=same; "FabricaLeitor"; "Leitor"; }',
])

# ------------------------------------------------------------------ 10. importadores
diagrama("10_importadores", "10. Importadores por banco (Simple Factory)", [
    classe("FabricaImportador", "importacao", [], ["+ criar(banco): Importador"], estereotipo="protocol · aplicação"),
    classe("Importador", "importacao", ["+ banco: Banco"], ["+ importar(registros): list[ItemExtrato]"],
           estereotipo="interface · aplicação"),
    classe("CriadorImportador", "importacao", [], ["+ criar(banco): Importador"], estereotipo="factory"),
    classe("ImportadorPorCampos", "importacao", ["+ campos_obrigatorios"],
           ["+ importar(registros)  «método-molde»", "# _data / _valor", "# _identificador / _descricao"],
           abstrata=True),
    classe("ImportadorNubank", "importacao"),
    classe("ImportadorBancoDoBrasil", "importacao"),
    implementa("CriadorImportador", "FabricaImportador"),
    implementa("ImportadorPorCampos", "Importador"),
    heranca("ImportadorNubank", "ImportadorPorCampos"),
    heranca("ImportadorBancoDoBrasil", "ImportadorPorCampos"),
    dependencia("CriadorImportador", "ImportadorPorCampos", "cria pelo\\nbanco"),
    classe("ItemExtrato", "consolidacao", estereotipo="dataclass · domínio", referencia=True),
    classe("Banco", "consolidacao", estereotipo="enum · domínio", referencia=True),
    dependencia("Importador", "ItemExtrato", "cria"),
    dependencia("FabricaImportador", "Banco"),
    '{ rank=same; "FabricaImportador"; "Importador"; }',
])

# ------------------------------------------------------------------ 11. exportação
# Layout clássico do Factory Method, em colunas:
#   ExportadorRelatorio | ExportadorX | DocumentoX | Documento
# Com rankdir=RL, a ponta da seta fica à esquerda; as setas que precisam apontar
# para a direita são escritas ao contrário, com dir=back.
diagrama("11_exportacao", "11. Exportação do relatório (Factory Method)", [
    classe("ExportadorRelatorio", "exportacao", [],
           ["+ gerar(relatorio)", "+ exportar(relatorio, pasta)", "+ criar_documento()  «abstract»"],
           abstrata=True),
    classe("Documento", "exportacao", ["+ extensao: str"],
           ["+ adicionar_titulo()", "+ adicionar_tabela()", "+ conteudo()"], abstrata=True),
    *[classe(f"Exportador{f}", "exportacao", [], ["+ criar_documento()"]) for f in ("CSV", "HTML", "Markdown")],
    *[classe(f"Documento{f}", "exportacao") for f in ("CSV", "HTML", "Markdown")],
    *[heranca(f"Exportador{f}", "ExportadorRelatorio") for f in ("CSV", "HTML", "Markdown")],
    *[f'"Documento{f}" -> "Exportador{f}" [dir=back, arrowtail=vee, style=dashed, label="cria"];'
      for f in ("CSV", "HTML", "Markdown")],
    *[f'"Documento" -> "Documento{f}" [dir=back, arrowtail=empty, arrowsize=1.1];'
      for f in ("CSV", "HTML", "Markdown")],
    *[f'{{ rank=same; "Exportador{f}"; }}' for f in ("CSV",)],
], rankdir="RL", extra=", ranksep=0.3, nodesep=0.2")

# ------------------------------------------------------------------ 12. repositórios
diagrama("12_repositorios", "12. Repositórios: contratos no domínio, implementações na infraestrutura", [
    classe("RepositorioConta", "repositorio", [],
           ["+ adicionar(conta)", "+ obter(id): Conta", "+ listar(): list[Conta]", "+ atualizar(conta)"],
           abstrata=True, estereotipo="contrato · domínio"),
    classe("RepositorioLancamento", "repositorio", [],
           ["+ adicionar(lancamento)", "+ obter(id): Lancamento", "+ listar()", "+ atualizar(lancamento)",
            "+ listar_por_periodo(inicio, fim)", "+ listar_da_conta(conta_id, inicio, fim)",
            "+ verificar_forma_pagamento(forma)", "+ verificar_rendimento(estrategia)"],
           abstrata=True, estereotipo="contrato · domínio"),
    classe("RepositorioContaMemoria", "repositorio", ["- dict[int, Conta]"]),
    classe("RepositorioLancamentoMemoria", "repositorio", ["- dict[int, Lancamento]"]),
    classe("RepositorioContaSQLite", "repositorio", ["- conexao"], ["- _reconstituir(linha)"]),
    classe("RepositorioLancamentoSQLite", "repositorio", ["- conexao"], ["- _reconstituir(linha)"]),
    heranca("RepositorioContaMemoria", "RepositorioConta"),
    heranca("RepositorioContaSQLite", "RepositorioConta"),
    heranca("RepositorioLancamentoMemoria", "RepositorioLancamento"),
    heranca("RepositorioLancamentoSQLite", "RepositorioLancamento"),
    agregacao("RepositorioLancamentoSQLite", "RepositorioConta", "1", "injetado:\\nreconstitui a conta"),
], rankdir="BT", extra=", nodesep=0.25")

# ------------------------------------------------------------------ 13. casos de uso
_USO = "servico"
diagrama("13_casos_de_uso", "13. Casos de uso e seus colaboradores", [
    *[classe(n, _USO, [], ["+ executar(...)"]) for n in (
        "CadastrarConta", "ListarContas", "RegistrarReceita", "RegistrarDespesa", "AplicarInvestimento",
        "ReclassificarLancamento", "ImportarExtrato", "ConciliarExtrato", "LancarPendenciasDoExtrato",
        "GerarRelatorioMensal", "ListarLancamentosDoMes")],
    classe("RepositorioConta", "repositorio", estereotipo="contrato · domínio", referencia=True, abstrata=True),
    classe("RepositorioLancamento", "repositorio", estereotipo="contrato · domínio", referencia=True, abstrata=True),
    classe("FabricaLeitor", "importacao", estereotipo="porta · aplicação", referencia=True),
    classe("FabricaImportador", "importacao", estereotipo="porta · aplicação", referencia=True),
    classe("Exportador", "exportacao", estereotipo="porta · aplicação", referencia=True),
    *[dependencia(u, "RepositorioConta") for u in (
        "CadastrarConta", "ListarContas", "RegistrarReceita", "RegistrarDespesa", "AplicarInvestimento",
        "ConciliarExtrato", "LancarPendenciasDoExtrato")],
    *[dependencia(u, "RepositorioLancamento") for u in (
        "RegistrarReceita", "RegistrarDespesa", "AplicarInvestimento", "ReclassificarLancamento",
        "ConciliarExtrato", "LancarPendenciasDoExtrato", "GerarRelatorioMensal", "ListarLancamentosDoMes")],
    dependencia("ImportarExtrato", "FabricaLeitor"),
    dependencia("ImportarExtrato", "FabricaImportador"),
    dependencia("ConciliarExtrato", "ImportarExtrato", "reaproveita"),
    dependencia("GerarRelatorioMensal", "Exportador"),
], rankdir="LR", extra=", nodesep=0.12, ranksep=1.1")

# ------------------------------------------------------------------ 14. camadas
def _pasta(nome, cor, modulos):
    linhas = "".join(f'<TR><TD ALIGN="LEFT">{m}</TD></TR>' for m in modulos)
    return (f'"{nome}" [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" COLOR="#455A64">'
            f'<TR><TD BGCOLOR="{cor}" CELLPADDING="5"><B>{nome}/</B></TD></TR>{linhas}</TABLE>>];')

diagrama("14_camadas", "14. Quatro camadas e a regra de dependência", [
    '"main.py" [shape=box, style="rounded,filled", fillcolor="#FAFAFA", label=<<B>main.py</B><BR/>'
    '<FONT POINT-SIZE="9">lê argumentos, escolhe cenário ou menu</FONT>>];',
    '"composicao.py" [shape=box, style="rounded,filled", fillcolor="#FAFAFA", label=<<B>composicao.py</B><BR/>'
    '<FONT POINT-SIZE="9">raiz de composição</FONT>>];',
    _pasta("entrada", CORES["entrada"], ["cenario (dados fixos)", "menu (terminal)"]),
    _pasta("infraestrutura", CORES["importacao"],
           ["leitores, importadores, exportacao", "repositorios_memoria / _sqlite", "barramento_em_memoria",
            "auditoria, notificacao"]),
    _pasta("aplicacao", CORES["servico"], ["casos_de_uso/", "manipuladores", "portas (contratos de saída)",
                                           "relatorio"]),
    _pasta("dominio", CORES["lancamento"], ["entidades e regras", "estratégias (Strategy)", "eventos, orcamento",
                                             "classificacao (Chain)", "repositorios (contratos)"]),
    dependencia("main.py", "entrada"),
    dependencia("main.py", "composicao.py", "monta"),
    dependencia("entrada", "composicao.py", "recebe a\\nAplicacao"),
    dependencia("entrada", "aplicacao", "chama os\\ncasos de uso"),
    dependencia("entrada", "dominio", "tipos\\n(Banco, Pix...)"),
    dependencia("composicao.py", "infraestrutura"),
    dependencia("composicao.py", "aplicacao"),
    dependencia("infraestrutura", "aplicacao", "implementa\\nas portas"),
    dependencia("infraestrutura", "dominio", "implementa os\\nrepositórios"),
    dependencia("aplicacao", "dominio"),
    '{ rank=same; "main.py"; }',
    '{ rank=same; "entrada"; "composicao.py"; }',
], rankdir="TB", extra=", nodesep=0.45, ranksep=0.45")

# ------------------------------------------------------------------ 15. eventos e barramento
diagrama("15_eventos", "15. Eventos e barramento: quem publica não conhece quem reage", [
    classe("Casos de uso", "servico", estereotipo="publicam depois de guardar", referencia=True),
    classe("LancamentoRegistrado", "evento", ["+ lancamento_id, conta_id", "+ tipo, e_despesa", "+ valor, data",
                                              "+ categoria, descricao"], ["+ de(lancamento)"],
           estereotipo="evento · frozen"),
    classe("LancamentoReclassificado", "evento", ["+ lancamento_id, e_despesa", "+ valor, data",
                                                  "+ categoria_anterior, categoria_nova"],
           estereotipo="evento · frozen"),
    classe("ExtratoConciliado", "evento", ["+ conta_id, banco, inicio, fim", "+ status, contagens"],
           estereotipo="evento · frozen"),
    classe("BarramentoEventos", "evento", [], ["+ inscrever(tipo, manipulador)", "+ publicar(evento)"],
           abstrata=True, estereotipo="porta · aplicação"),
    classe("BarramentoEmMemoria", "evento", ["- manipuladores: dict[type, list]", "- ao_falhar: função | None"],
           ["+ publicar(evento)  «isola a falha»"], estereotipo="infraestrutura"),
    classe("Manipulador", "servico", [], ["+ __call__(evento)"], estereotipo="função ou objeto"),
    dependencia("Casos de uso", "LancamentoRegistrado", "cria"),
    dependencia("Casos de uso", "LancamentoReclassificado", "cria"),
    dependencia("Casos de uso", "ExtratoConciliado", "cria"),
    dependencia("Casos de uso", "BarramentoEventos", "publicar"),
    implementa("BarramentoEmMemoria", "BarramentoEventos"),
    agregacao("BarramentoEmMemoria", "Manipulador", "*", "por tipo\\nde evento"),
], rankdir="LR", extra=", nodesep=0.25, ranksep=0.5")

# ------------------------------------------------------------------ 16. manipuladores
diagrama("16_manipuladores", "16. Manipuladores e as portas que eles usam", [
    classe("Manipulador", "servico", estereotipo="função ou objeto", referencia=True),
    classe("RegistrarAuditoria", "servico", [], ["+ __call__(evento)"], estereotipo="manipulador · 3 eventos"),
    classe("AlertarOrcamentoEstourado", "servico", ["- orcamentos: dict"], ["+ __call__(evento)"],
           estereotipo="manipulador · 2 eventos"),
    classe("Orcamento", "lancamento", ["+ categoria", "+ limite_mensal"], ["+ foi_estourado_por(valor, gasto)"],
           estereotipo="domínio"),
    classe("RegistroAuditoria", "consolidacao", [], ["+ registrar(entrada)", "+ entradas()"], abstrata=True,
           estereotipo="porta · aplicação"),
    classe("Notificador", "consolidacao", [], ["+ notificar(mensagem)"], abstrata=True,
           estereotipo="porta · aplicação"),
    classe("RegistroAuditoriaMemoria", "consolidacao"),
    classe("RegistroAuditoriaSQLite", "consolidacao"),
    classe("NotificadorTerminal", "consolidacao"),
    classe("RepositorioLancamento", "repositorio", estereotipo="contrato · domínio", referencia=True, abstrata=True),
    # De cima para baixo: o papel, os manipuladores, o que eles usam, as implementações.
    # As setas de "implementa" e "herda" apontam para cima, por isso são escritas ao contrário (dir=back).
    *[f'"Manipulador" -> "{m}" [dir=back, arrowtail=empty, style=dashed, arrowsize=1.1];'
      for m in ("RegistrarAuditoria", "AlertarOrcamentoEstourado")],
    agregacao("RegistrarAuditoria", "RegistroAuditoria", "1"),
    agregacao("AlertarOrcamentoEstourado", "Orcamento", "*"),
    agregacao("AlertarOrcamentoEstourado", "Notificador", "1"),
    agregacao("AlertarOrcamentoEstourado", "RepositorioLancamento", "1", "soma o mês"),
    *[f'"{mae}" -> "{filha}" [dir=back, arrowtail=empty, arrowsize=1.1];' for mae, filha in (
        ("RegistroAuditoria", "RegistroAuditoriaMemoria"), ("RegistroAuditoria", "RegistroAuditoriaSQLite"),
        ("Notificador", "NotificadorTerminal"))],
], rankdir="TB", extra=", nodesep=0.2, ranksep=0.4")

# ------------------------------------------------------------------ 17. classificação (Chain of Responsibility)
diagrama("17_classificacao", "17. Classificação do extrato (Chain of Responsibility)", [
    classe("RegraDeClassificacao", "estrategia", ["+ nome: str", "- _proxima: RegraDeClassificacao"],
           ["+ encadear(proxima)", "+ classificar(item): Classificacao", "# _tentar(item): str | None  «abstract»"],
           abstrata=True),
    classe("PorHistorico", "estrategia", [], ["# _tentar(item)"]),
    classe("PorPalavraChave", "estrategia", ["- regras: palavra → categoria"], ["# _tentar(item)"]),
    classe("CategoriaProvisoria", "estrategia", [], ["# _tentar(item): \"A Classificar\""]),
    classe("Classificacao", "estrategia", ["+ categoria: str", "+ regra: str"], estereotipo="dataclass"),
    classe("LancarPendenciasDoExtrato", "servico", estereotipo="caso de uso", referencia=True),
    classe("RepositorioLancamento", "repositorio", estereotipo="contrato · domínio", referencia=True, abstrata=True),
    heranca("PorHistorico", "RegraDeClassificacao"),
    heranca("PorPalavraChave", "RegraDeClassificacao"),
    heranca("CategoriaProvisoria", "RegraDeClassificacao"),
    '"RegraDeClassificacao" -> "RegraDeClassificacao" [arrowhead=vee, headlabel="0..1", label="próxima"];',
    agregacao("PorHistorico", "RepositorioLancamento", "1", "o que você\\njá decidiu"),
    dependencia("RegraDeClassificacao", "Classificacao", "cria"),
    agregacao("LancarPendenciasDoExtrato", "RegraDeClassificacao", "1", "primeiro elo\\n(injetado)"),
], rankdir="BT", extra=", nodesep=0.3")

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
renderizar("0_legenda")

print("ok", sorted(p.name for p in SAIDA.iterdir()))
