"""Serviço que coordena o fluxo: ler o extrato → importar → conciliar → gerar o relatório.

O serviço RECEBE seus colaboradores pelo construtor (injeção de dependências) e não
sabe quais classes concretas estão por trás deles. Quem decide isso é a raiz de
composição (financeiro/app.py).
"""
from pathlib import Path
from typing import Iterable, List

from financeiro.cartao import Cartao
from financeiro.conciliador import ConciliadorBancario, ItemExtrato, ResultadoConciliacao
from financeiro.conta import ContaBancaria
from financeiro.exportacao import ExportadorRelatorio
from financeiro.fechamento import Fechamento
from financeiro.importacao.importadores import Banco, CriadorImportador
from financeiro.importacao.leitores import CriadorLeitor
from financeiro.lancamento import Lancamento
from financeiro.relatorio import RelatorioExtrato


class ServicoImportacao:
    def __init__(
        self,
        criador_leitor: CriadorLeitor,
        criador_importador: CriadorImportador,
        exportador: ExportadorRelatorio,
    ) -> None:
        # Sem valores padrão de propósito: um padrão que instancia uma classe concreta
        # aqui dentro esconderia a dependência e anularia a injeção.
        self._criador_leitor = criador_leitor
        self._criador_importador = criador_importador
        self._exportador = exportador

    def importar_extrato(self, caminho: Path, banco: Banco) -> List[ItemExtrato]:
        """Lê o arquivo (o leitor depende do formato) e interpreta os registros (o importador depende do banco)."""
        leitor = self._criador_leitor.criar_para(caminho)
        registros = leitor.ler(caminho)
        importador = self._criador_importador.criar(banco)
        return importador.importar(registros)

    def conciliar(
        self,
        caminho_extrato: Path,
        banco: Banco,
        conta: ContaBancaria,
        lancamentos: Iterable[Lancamento],
        cartoes: Iterable[Cartao] = (),
        tolerancia_dias: int = 0,
    ) -> ResultadoConciliacao:
        # O conciliador é criado aqui dentro, e não injetado: ele não é um serviço
        # reaproveitável, e sim um objeto de trabalho que depende da conta e do
        # extrato desta chamada específica.
        conciliador = ConciliadorBancario(conta, tolerancia_dias=tolerancia_dias)
        conciliador.carregar_extrato(self.importar_extrato(caminho_extrato, banco))
        conciliador.sincronizar_lancamentos(lancamentos)
        conciliador.sincronizar_faturas(cartoes)
        return conciliador.conciliar()

    def gerar_relatorio(
        self,
        fechamento: Fechamento,
        conciliacao: ResultadoConciliacao,
        pasta_saida: Path,
        nome: str = "relatorio",
    ) -> Path:
        relatorio = RelatorioExtrato(fechamento, conciliacao)
        return self._exportador.exportar(relatorio, pasta_saida, nome)

    def processar_mes(
        self,
        caminho_extrato: Path,
        banco: Banco,
        conta: ContaBancaria,
        fechamento: Fechamento,
        pasta_saida: Path,
        lancamentos_anteriores: Iterable[Lancamento] = (),
        cartoes: Iterable[Cartao] = (),
        tolerancia_dias: int = 0,
    ) -> Path:
        """O fluxo completo do mês: importa o extrato, concilia com os lançamentos e exporta o relatório.

        `lancamentos_anteriores` são movimentos de outros meses que ainda podem aparecer
        no extrato (ex.: compras do mês passado cuja fatura foi paga neste mês).
        """
        lancamentos = [*fechamento.lancamentos, *lancamentos_anteriores]
        conciliacao = self.conciliar(caminho_extrato, banco, conta, lancamentos, cartoes, tolerancia_dias)
        nome = f"relatorio_{fechamento.ano}_{fechamento.mes:02d}"
        return self.gerar_relatorio(fechamento, conciliacao, pasta_saida, nome)
