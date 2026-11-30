"""Classificação automática dos movimentos do extrato: Chain of Responsibility.

A dor: um movimento que só existia no extrato entrava sempre como "A Classificar",
e a pessoa reclassificava à mão, todo mês, as mesmas tarifas, a mesma farmácia,
o mesmo pagamento de fatura. Cada critério novo ("se a descrição tem TARIFA...")
seria mais um `if` dentro do caso de uso.

Agora cada critério é um ELO: tenta classificar e, se não souber, passa ao
próximo. A corrente é montada na raiz de composição; acrescentar, tirar ou
reordenar um critério não abre nenhum elo nem o caso de uso.

    PorHistorico → PorPalavraChave → CategoriaProvisoria
    (o que você      (regras fixas)     (o fim da corrente:
     já decidiu)                         nunca passa adiante)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Mapping, Optional

from financeiro.dominio.categoria import normalizar
from financeiro.dominio.conciliador import descricao_de_origem
from financeiro.dominio.extrato import ItemExtrato
from financeiro.dominio.repositorios import RepositorioLancamento

CATEGORIA_PROVISORIA = "A Classificar"


@dataclass(frozen=True)
class Classificacao:
    """O resultado: em que categoria o movimento entra e qual elo decidiu."""

    categoria: str
    regra: str


class RegraDeClassificacao(ABC):
    """Um elo da corrente.

    `classificar` é o roteiro fixo (tenta; se não souber, repassa); cada elo
    concreto só implementa `_tentar`, devolvendo o nome da categoria ou None.
    """

    nome: str = "regra"

    def __init__(self) -> None:
        self._proxima: Optional["RegraDeClassificacao"] = None

    def encadear(self, proxima: "RegraDeClassificacao") -> "RegraDeClassificacao":
        """Liga o próximo elo e o devolve, para escrever a corrente em sequência."""
        self._proxima = proxima
        return proxima

    def classificar(self, item: ItemExtrato) -> Classificacao:
        categoria = self._tentar(item)
        if categoria is not None:
            return Classificacao(categoria, self.nome)
        if self._proxima is None:
            raise LookupError(
                f"Nenhuma regra classificou '{item.descricao_bruta}'. "
                "A corrente precisa terminar num elo que sempre decide (CategoriaProvisoria)."
            )
        return self._proxima.classificar(item)

    @abstractmethod
    def _tentar(self, item: ItemExtrato) -> Optional[str]:
        ...


def montar_corrente(*regras: RegraDeClassificacao) -> RegraDeClassificacao:
    """Encadeia os elos na ordem dada e devolve o primeiro."""
    if not regras:
        raise ValueError("A corrente de classificação precisa de pelo menos uma regra.")
    for atual, proxima in zip(regras, regras[1:]):
        atual.encadear(proxima)
    return regras[0]


class PorHistorico(RegraDeClassificacao):
    """Repete a categoria que a pessoa já deu ao MESMO movimento do banco antes.

    É o elo que justifica objetos em vez de uma lista de funções: ele tem uma
    dependência (o repositório) e consulta o que já está guardado.
    """

    nome = "histórico"

    def __init__(self, repositorio_lancamento: RepositorioLancamento) -> None:
        super().__init__()
        self._repositorio_lancamento = repositorio_lancamento

    def _tentar(self, item: ItemExtrato) -> Optional[str]:
        procurada = normalizar(item.descricao_bruta)
        # do mais novo para o mais antigo: vale a decisão mais recente
        for lancamento in reversed(self._repositorio_lancamento.listar()):
            origem = descricao_de_origem(lancamento)
            if (origem is not None and normalizar(origem) == procurada
                    and lancamento.categoria.nome != CATEGORIA_PROVISORIA):
                return lancamento.categoria.nome
        return None


class PorPalavraChave(RegraDeClassificacao):
    """Classifica pela primeira palavra-chave encontrada na descrição do banco."""

    nome = "palavra-chave"

    def __init__(self, regras: Mapping[str, str]) -> None:
        super().__init__()
        if not regras:
            raise ValueError("Informe pelo menos uma palavra-chave.")
        # a ordem do dicionário é a ordem de prioridade
        self._regras = [(normalizar(chave), categoria) for chave, categoria in regras.items()]

    def _tentar(self, item: ItemExtrato) -> Optional[str]:
        descricao = normalizar(item.descricao_bruta)
        for chave, categoria in self._regras:
            if chave in descricao:
                return categoria
        return None


class CategoriaProvisoria(RegraDeClassificacao):
    """O fim da corrente: o que ninguém soube classificar fica para a pessoa decidir."""

    nome = "sem regra"

    def _tentar(self, item: ItemExtrato) -> Optional[str]:
        return CATEGORIA_PROVISORIA
