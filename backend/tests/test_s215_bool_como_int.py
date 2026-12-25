"""S-215 varredura 2026-12-25: bool aceito como int nos
schemas de entrada (mesma classe S-196/S-202..S-214).

O pydantic converte true em 1 nos campos int: AttemptIn
question_id=true casava a questao 1, elapsed_seconds/
quantidade/duracao_segundos/meta_segundos/pausas_segundos
=true viravam 1 inventado e atualizadoEm=true virava
carimbo de sincronia 1. Campo de acao recusa bool (422);
atualizadoEm bool vale 0 sem derrubar a sincronia
(padrao S-184: carimbo corrompido corta, nao recusa).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pydantic import ValidationError  # noqa: E402

from app import schemas as s  # noqa: E402


class _Recusa:
    """pytest.raises minimo (venv-backend nao tem pytest)."""

    def __enter__(self):
        return self

    def __exit__(self, tipo, exc, tb):
        assert tipo is not None and issubclass(tipo, ValidationError), exc
        return True


def test_question_id_bool_recusa():
    with _Recusa():
        s.AttemptIn(question_id=True)
    with _Recusa():
        s.AttemptIn(question_id=False)


def test_elapsed_bool_recusa():
    with _Recusa():
        s.AttemptIn(question_id=5, elapsed_seconds=True)


def test_quantidade_bool_recusa():
    with _Recusa():
        s.GerarQuestoesIn(quantidade=True)


def test_duracao_bool_recusa():
    with _Recusa():
        s.SimuladoIn(duracao_segundos=True)


def test_meta_bool_recusa():
    with _Recusa():
        s.SessaoEstudoIniciarIn(meta_segundos=True)


def test_pausas_bool_recusa():
    with _Recusa():
        s.SessaoEstudoEncerrarIn(pausas_segundos=True)


def test_atualizado_em_bool_vale_zero_sem_recusar():
    assert s.CronometroIn(atualizadoEm=True).atualizadoEm == 0
    assert s.CronometroIn(atualizadoEm=False).atualizadoEm == 0
    assert s.EstadoItemIn(atualizadoEm=True).atualizadoEm == 0
    # Lote do /estado com item corrompido nao derruba os bons.
    lote = s.EstadoIn(itens={
        "ruim": {"valor": 1, "atualizadoEm": True},
        "bom": {"valor": 2, "atualizadoEm": 1700000000000},
    })
    assert lote.itens["ruim"].atualizadoEm == 0
    assert lote.itens["bom"].atualizadoEm == 1700000000000


def test_valores_legitimos_intactos():
    a = s.AttemptIn(question_id=5, elapsed_seconds=30)
    assert (a.question_id, a.elapsed_seconds) == (5, 30)
    assert s.GerarQuestoesIn(quantidade=5).quantidade == 5
    assert s.SimuladoIn(duracao_segundos=3600).duracao_segundos == 3600
    assert s.SimuladoIn(duracao_segundos=None).duracao_segundos is None
    assert s.SessaoEstudoIniciarIn(meta_segundos=1800).meta_segundos == 1800
    assert s.SessaoEstudoEncerrarIn(pausas_segundos=60).pausas_segundos == 60
    assert s.CronometroIn(atualizadoEm=1700000000000).atualizadoEm == 1700000000000
    # S-184 segue: atualizadoEm absurdo corta, nao recusa.
    assert s.CronometroIn(atualizadoEm=10 ** 18).atualizadoEm == 253402300799999
