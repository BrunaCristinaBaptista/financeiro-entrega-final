"""Menu de terminal: traduz o que a pessoa digita em chamadas aos casos de uso.

Nenhuma ação tem regra de negócio: cada uma lê o que precisa, chama UM caso de uso
e escreve o resultado. `entrada` e `saida` chegam de fora, como qualquer outra
dependência: no terminal, `input` e `print`; nos testes, uma sessão roteirizada.
"""
import calendar
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Dict, List, Optional

from financeiro.composicao import Aplicacao
from financeiro.dominio.conciliador import ResultadoConciliacao
from financeiro.dominio.extrato import Banco
from financeiro.dominio.forma_pagamento import CartaoDebito, Dinheiro, FormaPagamento, Pix, Transferencia
from financeiro.dominio.repositorios import ContaNaoEncontradaError, LancamentoNaoEncontradoError
from financeiro.entrada.cenario import EXTRATO_OUTUBRO

OPCOES = """
1. Listar contas
2. Cadastrar conta
3. Registrar receita
4. Registrar despesa
5. Ver lançamentos do mês
6. Reclassificar lançamento
7. Conciliar extrato
8. Lançar o que só está no extrato (última conciliação)
9. Gerar relatório do mês
10. Ver auditoria
0. Sair"""

FORMAS: Dict[str, Callable[[], FormaPagamento]] = {
    "1": Dinheiro, "2": Pix, "3": CartaoDebito, "4": Transferencia,
}
BANCOS = {"1": Banco.NUBANK, "2": Banco.BANCO_DO_BRASIL}

# Fronteira do sistema: estes erros viram mensagens; qualquer outro é um defeito e deve aparecer.
ERROS_DE_QUEM_USA = (ValueError, TypeError, LookupError, ContaNaoEncontradaError,
                     LancamentoNaoEncontradoError, FileNotFoundError)


class Menu:

    def __init__(self, app: Aplicacao, entrada: Callable[[str], str] = input,
                 saida: Callable[[str], None] = print, pasta_saida: Path = Path("saida")) -> None:
        self._app = app
        self._entrada = entrada
        self._saida = saida
        self._pasta_saida = pasta_saida
        # A última conciliação vive só durante a sessão (não é persistida).
        self._ultima: Optional[tuple[int, ResultadoConciliacao]] = None
        self._acoes: Dict[str, Callable[[], None]] = {
            "1": self._listar_contas,
            "2": self._cadastrar_conta,
            "3": self._registrar_receita,
            "4": self._registrar_despesa,
            "5": self._ver_lancamentos_do_mes,
            "6": self._reclassificar,
            "7": self._conciliar,
            "8": self._lancar_pendencias,
            "9": self._gerar_relatorio,
            "10": self._ver_auditoria,
        }

    def executar(self) -> None:
        while True:
            self._saida(OPCOES)
            opcao = self._entrada("Opção: ").strip()
            if opcao == "0":
                self._saida("Até logo.")
                return
            acao = self._acoes.get(opcao)
            if acao is None:
                self._saida("Opção inválida.")
                continue
            self._executar_com_seguranca(acao)

    def _executar_com_seguranca(self, acao: Callable[[], None]) -> None:
        # Os casos de uso lançam as exceções de sempre; aqui elas viram a linguagem do terminal.
        try:
            acao()
        except FileNotFoundError as erro:
            self._saida(f"Erro: arquivo não encontrado: {erro.filename}")
        except ERROS_DE_QUEM_USA as erro:
            self._saida(f"Erro: {erro}")

    # ------------------------------------------------------------- leitura

    def _perguntar(self, pergunta: str) -> str:
        return self._entrada(pergunta).strip()

    def _ler_texto(self, pergunta: str, obrigatorio: bool = True) -> Optional[str]:
        texto = self._perguntar(pergunta)
        if not texto and obrigatorio:
            raise ValueError("este campo é obrigatório")
        return texto or None

    def _ler_inteiro(self, pergunta: str) -> int:
        texto = self._perguntar(pergunta)
        try:
            return int(texto)
        except ValueError:
            raise ValueError("digite um número inteiro") from None

    def _ler_valor(self, pergunta: str) -> Decimal:
        """Aceita 1234.56, 1234,56 e 1.234,56."""
        texto = self._perguntar(pergunta).replace("R$", "").replace(" ", "")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            return Decimal(texto)
        except InvalidOperation:
            raise ValueError("digite um valor como 1.234,56") from None

    def _ler_data(self, pergunta: str) -> date:
        texto = self._perguntar(pergunta)
        try:
            return datetime.strptime(texto, "%d/%m/%Y").date()
        except ValueError:
            raise ValueError("digite a data como dd/mm/aaaa") from None

    def _ler_mes(self) -> tuple[int, int]:
        texto = self._perguntar("Mês (mm/aaaa): ")
        try:
            mes, ano = (int(parte) for parte in texto.split("/"))
        except ValueError:
            raise ValueError("digite o mês como mm/aaaa") from None
        if not 1 <= mes <= 12:
            raise ValueError("o mês deve estar entre 1 e 12")
        return mes, ano

    def _escolher(self, pergunta: str, opcoes: Dict[str, object]):
        escolha = self._perguntar(pergunta)
        if escolha not in opcoes:
            raise ValueError(f"escolha uma destas opções: {', '.join(opcoes)}")
        return opcoes[escolha]

    # ------------------------------------------------------------- ações

    def _listar_contas(self) -> None:
        contas = self._app.listar_contas.executar()
        if not contas:
            self._saida("Nenhuma conta cadastrada.")
        for conta in contas:
            self._saida(f"{conta.id}. {conta.nome}: {conta.saldo_formatado}")

    def _cadastrar_conta(self) -> None:
        nome = self._ler_texto("Nome da conta: ")
        saldo = self._ler_valor("Saldo inicial: ")
        instituicao = self._ler_texto("Banco (vazio = carteira física): ", obrigatorio=False)
        conta = self._app.cadastrar_conta.executar(nome, saldo, instituicao=instituicao)
        tipo = "Conta bancária" if instituicao else "Carteira física"
        self._saida(f"{tipo} {conta.id} cadastrada: {conta.nome}, {conta.saldo_formatado}.")

    def _registrar_receita(self) -> None:
        conta_id = self._ler_inteiro("Id da conta: ")
        valor = self._ler_valor("Valor: ")
        dia = self._ler_data("Data (dd/mm/aaaa): ")
        categoria = self._ler_texto("Categoria: ")
        observacao = self._ler_texto("Observação (opcional): ", obrigatorio=False)
        receita = self._app.registrar_receita.executar(conta_id, valor, dia, categoria, observacao)
        self._saida(f"Receita {receita.id} registrada: {receita.valor_formatado}.")

    def _registrar_despesa(self) -> None:
        conta_id = self._ler_inteiro("Id da conta: ")
        valor = self._ler_valor("Valor: ")
        dia = self._ler_data("Data (dd/mm/aaaa): ")
        forma = self._escolher("Forma (1 Dinheiro, 2 Pix, 3 Débito, 4 Transferência): ", FORMAS)()
        categoria = self._ler_texto("Categoria: ")
        observacao = self._ler_texto("Observação (opcional): ", obrigatorio=False)
        despesa = self._app.registrar_despesa.executar(conta_id, valor, dia, forma, categoria, observacao)
        self._saida(f"Despesa {despesa.id} registrada: {despesa.valor_formatado}.")

    def _ver_lancamentos_do_mes(self) -> None:
        mes, ano = self._ler_mes()
        resumo = self._app.listar_lancamentos_do_mes.executar(mes, ano)
        if not resumo.lancamentos:
            self._saida(f"Nenhum lançamento em {mes:02d}/{ano}.")
        for l in resumo.lancamentos:
            self._saida(f"{l.id}. {l.data:%d/%m} {l.valor_formatado} {l.categoria.nome} - {l.descricao}")

    def _reclassificar(self) -> None:
        lancamento_id = self._ler_inteiro("Id do lançamento: ")
        categoria = self._ler_texto("Nova categoria: ")
        lancamento = self._app.reclassificar_lancamento.executar(lancamento_id, categoria)
        self._saida(f"Lançamento {lancamento.id} agora está em {lancamento.categoria.nome}.")

    def _conciliar(self) -> None:
        conta_id = self._ler_inteiro("Id da conta: ")
        texto = self._ler_texto(f"Arquivo do extrato (vazio = {EXTRATO_OUTUBRO.name}): ", obrigatorio=False)
        caminho = Path(texto) if texto else EXTRATO_OUTUBRO
        banco = self._escolher("Banco (1 Nubank, 2 Banco do Brasil): ", BANCOS)
        mes, ano = self._ler_mes()
        inicio, fim = date(ano, mes, 1), date(ano, mes, calendar.monthrange(ano, mes)[1])
        resultado = self._app.conciliar_extrato.executar(caminho, banco, conta_id, inicio, fim, tolerancia_dias=1)
        self._ultima = (conta_id, resultado)
        self._saida(f"Conciliação: {resultado.status.value}. {len(resultado.conciliados)} conciliados, "
                    f"{len(resultado.pendentes_no_extrato)} só no extrato, "
                    f"{len(resultado.pendentes_no_sistema)} só no sistema.")
        for item in resultado.pendentes_no_extrato:
            self._saida(f"  extrato: {item.data:%d/%m} {item.descricao_bruta} ({item.valor})")

    def _lancar_pendencias(self) -> None:
        if self._ultima is None or not self._ultima[1].pendentes_no_extrato:
            self._saida("Nada a lançar: concilie um extrato antes (opção 7).")
            return
        conta_id, resultado = self._ultima
        lancadas = self._app.lancar_pendencias_do_extrato.executar(conta_id, resultado.pendentes_no_extrato)
        self._ultima = None  # já lançadas: lançar de novo duplicaria
        for p in lancadas:
            self._saida(f"{p.lancamento.id}. {p.lancamento.valor_formatado} -> {p.lancamento.categoria.nome} "
                        f"(por {p.classificacao.regra})")

    def _gerar_relatorio(self) -> None:
        mes, ano = self._ler_mes()
        caminho = self._app.gerar_relatorio_mensal.executar(mes, ano, self._pasta_saida)
        self._saida(f"Relatório gerado em: {caminho}")

    def _ver_auditoria(self) -> None:
        linhas: List[str] = self._app.listar_auditoria.executar()
        if not linhas:
            self._saida("Nenhuma entrada de auditoria.")
        for linha in linhas:
            self._saida(linha)
