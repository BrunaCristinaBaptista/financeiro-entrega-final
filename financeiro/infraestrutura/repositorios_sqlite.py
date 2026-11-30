"""Repositórios em SQLite: a segunda implementação dos mesmos contratos.

O repositório é o tradutor: o domínio fala objetos, o banco fala tabelas.

Decisões de mapeamento:
- Dinheiro e taxas são guardados como TEXT ("1234.56"), não REAL: REAL é ponto
  flutuante e reintroduziria o erro que o Decimal evita.
- Datas são TEXT no formato ISO (aaaa-mm-dd); comparar textos ISO dá a mesma
  ordem que comparar datas, então o WHERE e o ORDER BY funcionam direto.
- Uma tabela única `lancamento` para toda a hierarquia, com uma coluna `tipo` e
  colunas opcionais para cada subclasse. São só cinco tipos, com poucos campos
  próprios cada; uma tabela por subclasse exigiria JOINs em toda leitura.
- A categoria é guardada pelo nome (texto), como um valor: ela não tem identidade
  própria no sistema, e a descrição da categoria não é persistida.
- O lançamento aponta para a conta pelo id. Quem sabe reconstituir uma Conta é o
  repositório de contas, por isso ele chega por injeção.
- Entrega final: os repositórios não confirmam (COMMIT) sozinhos; gravam dentro
  de uma TransacaoSQLite. Se um caso de uso abriu uma transação maior, a gravação
  entra nela, e só o fim da transação de fora confirma tudo junto.
"""
import sqlite3
from datetime import date
from decimal import Decimal
from types import TracebackType
from typing import List, Optional, Type

from financeiro.aplicacao.portas import Transacao

from financeiro.dominio.categoria import Categoria
from financeiro.dominio.conta import CarteiraFisica, Conta, ContaBancaria
from financeiro.dominio.forma_pagamento import CartaoDebito, Dinheiro, Pix, Transferencia
from financeiro.dominio.lancamento import ContaRecorrente, Despesa, GastoFixo, Investimento, Lancamento, Receita
from financeiro.dominio.rendimento import (
    EstrategiaRendimento,
    RendimentoPoupanca,
    RendimentoPrefixado,
    SemRendimento,
)
from financeiro.dominio.repositorios import (
    ContaNaoEncontradaError,
    LancamentoNaoEncontradoError,
    RepositorioConta,
    RepositorioLancamento,
)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS conta (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo          TEXT NOT NULL CHECK (tipo IN ('bancaria', 'carteira')),
    nome          TEXT NOT NULL,
    instituicao   TEXT,
    agencia       TEXT,
    numero_conta  TEXT,
    saldo         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lancamento (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo             TEXT NOT NULL CHECK (tipo IN
                         ('receita', 'despesa', 'gasto_fixo', 'conta_recorrente', 'investimento')),
    conta_id         INTEGER NOT NULL REFERENCES conta(id),
    valor            TEXT NOT NULL,
    data             TEXT NOT NULL,
    categoria        TEXT NOT NULL,
    observacao       TEXT,
    -- despesas (e subclasses)
    forma_pagamento  TEXT,
    -- gasto fixo
    valor_esperado   TEXT,
    numero_parcela   INTEGER,
    total_parcelas   INTEGER,
    -- conta recorrente e investimento
    data_vencimento  TEXT,
    -- conta recorrente
    mes_competencia  INTEGER,
    ano_competencia  INTEGER,
    -- investimento
    produto          TEXT,
    rendimento       TEXT,
    taxa_rendimento  TEXT,
    saldo_atualizado TEXT
);

CREATE INDEX IF NOT EXISTS idx_lancamento_data ON lancamento (data);
CREATE INDEX IF NOT EXISTS idx_lancamento_conta_data ON lancamento (conta_id, data);
"""


def criar_esquema(conexao: sqlite3.Connection) -> None:
    conexao.executescript(ESQUEMA)


class TransacaoSQLite(Transacao):
    """Tudo-ou-nada sobre UMA conexão, com aninhamento.

    Cada `with` aumenta a profundidade; só quando o mais de fora termina é que
    se faz COMMIT (deu tudo certo) ou ROLLBACK (alguma exceção escapou).
    """

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._conexao = conexao
        self._profundidade = 0

    def __enter__(self) -> "TransacaoSQLite":
        self._profundidade += 1
        return self

    def __exit__(self, tipo: Optional[Type[BaseException]], erro: Optional[BaseException],
                 rastro: Optional[TracebackType]) -> None:
        self._profundidade -= 1
        if self._profundidade > 0:
            return  # ainda dentro de uma transação maior: quem decide é ela
        if tipo is None:
            self._conexao.commit()
        else:
            self._conexao.rollback()


def _texto(valor: Optional[Decimal]) -> Optional[str]:
    return None if valor is None else str(valor)


def _decimal(texto: Optional[str]) -> Optional[Decimal]:
    return None if texto is None else Decimal(texto)


def _data(texto: Optional[str]) -> Optional[date]:
    return None if texto is None else date.fromisoformat(texto)


# =====================================================================
# Contas
# =====================================================================

class RepositorioContaSQLite(RepositorioConta):

    _COLUNAS = "id, tipo, nome, instituicao, agencia, numero_conta, saldo"

    def __init__(self, conexao: sqlite3.Connection, transacao: Optional[TransacaoSQLite] = None) -> None:
        self._conexao = conexao
        self._transacao = transacao or TransacaoSQLite(conexao)

    def adicionar(self, conta: Conta) -> None:
        if conta.id is not None:
            raise ValueError("A conta já possui identidade.")
        with self._transacao:
            cursor = self._conexao.execute(
                "INSERT INTO conta (tipo, nome, instituicao, agencia, numero_conta, saldo) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                self._valores(conta),
            )
        conta.atribuir_id(cursor.lastrowid)

    def obter(self, id: int) -> Conta:
        linha = self._conexao.execute(
            f"SELECT {self._COLUNAS} FROM conta WHERE id = ?", (id,)
        ).fetchone()
        if linha is None:
            raise ContaNaoEncontradaError(f"Conta {id} não encontrada.")
        return self._reconstituir(linha)

    def listar(self) -> List[Conta]:
        linhas = self._conexao.execute(f"SELECT {self._COLUNAS} FROM conta ORDER BY id").fetchall()
        return [self._reconstituir(linha) for linha in linhas]

    def atualizar(self, conta: Conta) -> None:
        with self._transacao:
            cursor = self._conexao.execute(
                "UPDATE conta SET tipo = ?, nome = ?, instituicao = ?, agencia = ?, "
                "numero_conta = ?, saldo = ? WHERE id = ?",
                (*self._valores(conta), conta.id),
            )
        if cursor.rowcount == 0:
            raise ContaNaoEncontradaError("A conta nunca foi adicionada.")

    @staticmethod
    def _valores(conta: Conta) -> tuple:
        if isinstance(conta, ContaBancaria):
            return ("bancaria", conta.nome, conta.instituicao, conta.agencia, conta.numero_conta,
                    _texto(conta.saldo_atual))
        return ("carteira", conta.nome, None, None, None, _texto(conta.saldo_atual))

    @staticmethod
    def _reconstituir(linha: tuple) -> Conta:
        id, tipo, nome, instituicao, agencia, numero_conta, saldo = linha
        if tipo == "bancaria":
            conta = ContaBancaria(nome=nome, instituicao=instituicao, saldo_inicial=Decimal(saldo),
                                  agencia=agencia, numero_conta=numero_conta)
        else:
            conta = CarteiraFisica(nome=nome, saldo_inicial=Decimal(saldo))
        conta.atribuir_id(id)
        return conta


# =====================================================================
# Lançamentos
# =====================================================================

_FORMAS = {"dinheiro": Dinheiro, "pix": Pix, "debito": CartaoDebito, "transferencia": Transferencia}
_CODIGO_FORMA = {classe: codigo for codigo, classe in _FORMAS.items()}

_TIPOS = {
    Receita: "receita",
    Despesa: "despesa",
    GastoFixo: "gasto_fixo",
    ContaRecorrente: "conta_recorrente",
    Investimento: "investimento",
}
_CLASSE_TIPO = {codigo: classe for classe, codigo in _TIPOS.items()}


class RepositorioLancamentoSQLite(RepositorioLancamento):

    _COLUNAS = (
        "id, tipo, conta_id, valor, data, categoria, observacao, forma_pagamento, "
        "valor_esperado, numero_parcela, total_parcelas, data_vencimento, mes_competencia, "
        "ano_competencia, produto, rendimento, taxa_rendimento, saldo_atualizado"
    )

    def __init__(self, conexao: sqlite3.Connection, repositorio_conta: RepositorioConta,
                 transacao: Optional[TransacaoSQLite] = None) -> None:
        self._conexao = conexao
        self._transacao = transacao or TransacaoSQLite(conexao)
        # O lançamento aponta para uma conta: quem sabe reconstituir uma Conta é o
        # repositório de contas, então ele chega por injeção.
        self._repositorio_conta = repositorio_conta

    def adicionar(self, lancamento: Lancamento) -> None:
        self._garantir_persistivel(lancamento)
        if lancamento.id is not None:
            raise ValueError("O lançamento já possui identidade.")
        colunas = self._COLUNAS.split(", ")[1:]
        with self._transacao:
            cursor = self._conexao.execute(
                f"INSERT INTO lancamento ({', '.join(colunas)}) VALUES ({', '.join('?' * len(colunas))})",
                self._valores(lancamento),
            )
        lancamento.atribuir_id(cursor.lastrowid)

    def obter(self, id: int) -> Lancamento:
        linha = self._conexao.execute(
            f"SELECT {self._COLUNAS} FROM lancamento WHERE id = ?", (id,)
        ).fetchone()
        if linha is None:
            raise LancamentoNaoEncontradoError(f"Lançamento {id} não encontrado.")
        return self._reconstituir(linha)

    def listar(self) -> List[Lancamento]:
        return self._consultar("ORDER BY id")

    def atualizar(self, lancamento: Lancamento) -> None:
        self._garantir_persistivel(lancamento)
        colunas = self._COLUNAS.split(", ")[1:]
        with self._transacao:
            cursor = self._conexao.execute(
                f"UPDATE lancamento SET {', '.join(c + ' = ?' for c in colunas)} WHERE id = ?",
                (*self._valores(lancamento), lancamento.id),
            )
        if cursor.rowcount == 0:
            raise LancamentoNaoEncontradoError("O lançamento nunca foi adicionado.")

    def listar_por_periodo(self, inicio: date, fim: date) -> List[Lancamento]:
        return self._consultar("WHERE data BETWEEN ? AND ? ORDER BY data, id",
                               (inicio.isoformat(), fim.isoformat()))

    def listar_da_conta(self, conta_id: int, inicio: date, fim: date) -> List[Lancamento]:
        return self._consultar("WHERE conta_id = ? AND data BETWEEN ? AND ? ORDER BY data, id",
                               (conta_id, inicio.isoformat(), fim.isoformat()))

    # ------------------------------------------------------------- tradução

    def _consultar(self, filtro: str, parametros: tuple = ()) -> List[Lancamento]:
        linhas = self._conexao.execute(
            f"SELECT {self._COLUNAS} FROM lancamento {filtro}", parametros
        ).fetchall()
        return [self._reconstituir(linha) for linha in linhas]

    @staticmethod
    def _valores(l: Lancamento) -> tuple:
        """Objeto → linha, na ordem de _COLUNAS (sem o id)."""
        forma = valor_esperado = numero_parcela = total_parcelas = None
        data_vencimento = mes_competencia = ano_competencia = None
        produto = rendimento = taxa_rendimento = saldo_atualizado = None

        if isinstance(l, Despesa):
            forma = _CODIGO_FORMA[type(l.forma_pagamento)]
        if isinstance(l, GastoFixo):
            valor_esperado, numero_parcela, total_parcelas = _texto(l.valor_esperado), l.numero_parcela, l.total_parcelas
        if isinstance(l, ContaRecorrente):
            data_vencimento = l.data_vencimento.isoformat()
            mes_competencia, ano_competencia = l.mes_competencia, l.ano_competencia
        if isinstance(l, Investimento):
            produto = l.produto
            data_vencimento = l.data_vencimento.isoformat() if l.data_vencimento else None
            rendimento, taxa_rendimento = RepositorioLancamentoSQLite._rendimento_para_linha(l.estrategia_rendimento)
            saldo_atualizado = _texto(l.saldo_atualizado)

        return (
            _TIPOS[type(l)], l.conta.id, _texto(l.valor), l.data.isoformat(), l.categoria.nome,
            l.observacao, forma, valor_esperado, numero_parcela, total_parcelas, data_vencimento,
            mes_competencia, ano_competencia, produto, rendimento, taxa_rendimento, saldo_atualizado,
        )

    def _reconstituir(self, linha: tuple) -> Lancamento:
        """Linha → objeto, sem passar pelo construtor (reconstituir não é criar)."""
        (id, tipo, conta_id, valor, data_txt, categoria, observacao, forma, valor_esperado,
         numero_parcela, total_parcelas, data_vencimento, mes_competencia, ano_competencia,
         produto, rendimento, taxa_rendimento, saldo_atualizado) = linha

        classe = _CLASSE_TIPO[tipo]
        base = dict(
            id=id,
            valor=Decimal(valor),
            data=date.fromisoformat(data_txt),
            conta=self._repositorio_conta.obter(conta_id),
            categoria=Categoria.criar_ou_obter(categoria),
            observacao=observacao,
        )
        proprios: dict = {}
        if issubclass(classe, Despesa):
            proprios.update(forma_pagamento=_FORMAS[forma](), estabelecimento=None)
        if classe is GastoFixo:
            proprios.update(valor_esperado=Decimal(valor_esperado),
                            numero_parcela=numero_parcela, total_parcelas=total_parcelas)
        if classe is ContaRecorrente:
            proprios.update(data_vencimento=_data(data_vencimento),
                            mes_competencia=mes_competencia, ano_competencia=ano_competencia)
        if classe is Investimento:
            proprios.update(produto=produto, data_vencimento=_data(data_vencimento),
                            estrategia_rendimento=self._rendimento_da_linha(rendimento, taxa_rendimento),
                            saldo_atualizado=Decimal(saldo_atualizado))
        return classe.reconstituir(**base, **proprios)

    @staticmethod
    def _rendimento_para_linha(estrategia: EstrategiaRendimento) -> tuple:
        if isinstance(estrategia, RendimentoPoupanca):
            return "poupanca", _texto(estrategia.taxa_mensal)
        if isinstance(estrategia, RendimentoPrefixado):
            return "prefixado", _texto(estrategia.taxa_mensal)
        return "sem", None

    @staticmethod
    def _rendimento_da_linha(codigo: str, taxa: Optional[str]) -> EstrategiaRendimento:
        if codigo == "poupanca":
            return RendimentoPoupanca(Decimal(taxa))
        if codigo == "prefixado":
            return RendimentoPrefixado(Decimal(taxa))
        return SemRendimento()
