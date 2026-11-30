"""O barramento sozinho: entrega por tipo, ordem, e as duas posturas diante de uma falha."""
from dataclasses import dataclass

import pytest

from financeiro.infraestrutura.barramento_em_memoria import BarramentoEmMemoria


@dataclass(frozen=True)
class Aconteceu:
    n: int


@dataclass(frozen=True)
class OutraCoisa:
    pass


class AconteceuDeOutroJeito(Aconteceu):
    pass


def test_entrega_a_quem_se_inscreveu_no_tipo_na_ordem_de_inscricao():
    recebidos = []
    barramento = BarramentoEmMemoria()
    barramento.inscrever(Aconteceu, lambda e: recebidos.append(("a", e.n)))
    barramento.inscrever(Aconteceu, lambda e: recebidos.append(("b", e.n)))
    barramento.inscrever(OutraCoisa, lambda e: recebidos.append(("outra", None)))
    barramento.publicar(Aconteceu(1))
    assert recebidos == [("a", 1), ("b", 1)]


def test_assinatura_e_pelo_tipo_exato():
    recebidos = []
    barramento = BarramentoEmMemoria()
    barramento.inscrever(Aconteceu, recebidos.append)
    barramento.publicar(AconteceuDeOutroJeito(2))
    assert recebidos == []


def test_publicar_sem_inscritos_nao_faz_nada():
    BarramentoEmMemoria().publicar(Aconteceu(1))


def _que_falha(evento):
    raise RuntimeError("quebrei")


def test_sem_ao_falhar_o_erro_sobe_e_os_seguintes_nao_rodam():
    recebidos = []
    barramento = BarramentoEmMemoria()
    barramento.inscrever(Aconteceu, _que_falha)
    barramento.inscrever(Aconteceu, recebidos.append)
    with pytest.raises(RuntimeError, match="quebrei"):
        barramento.publicar(Aconteceu(1))
    assert recebidos == []


def test_com_ao_falhar_os_seguintes_continuam():
    recebidos, falhas = [], []
    barramento = BarramentoEmMemoria(ao_falhar=lambda evento, manipulador, erro: falhas.append(erro))
    barramento.inscrever(Aconteceu, _que_falha)
    barramento.inscrever(Aconteceu, recebidos.append)
    barramento.publicar(Aconteceu(1))
    assert recebidos == [Aconteceu(1)]
    assert len(falhas) == 1


def test_ao_falhar_recebe_o_evento_o_manipulador_e_o_erro():
    falhas = []
    barramento = BarramentoEmMemoria(ao_falhar=lambda *args: falhas.append(args))
    barramento.inscrever(Aconteceu, _que_falha)
    barramento.publicar(Aconteceu(7))
    [(evento, manipulador, erro)] = falhas
    assert (evento, manipulador, str(erro)) == (Aconteceu(7), _que_falha, "quebrei")


def test_um_manipulador_pode_inscrever_outro_sem_alterar_a_entrega_em_curso():
    """O laço percorre uma cópia da lista: quem é inscrito durante a entrega só recebe o próximo evento."""
    recebidos = []
    barramento = BarramentoEmMemoria()

    def inscreve_mais_um(evento):
        barramento.inscrever(Aconteceu, recebidos.append)

    barramento.inscrever(Aconteceu, inscreve_mais_um)
    barramento.publicar(Aconteceu(1))
    assert recebidos == []
    barramento.publicar(Aconteceu(2))
    assert recebidos == [Aconteceu(2)]
