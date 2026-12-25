"""S-216 varredura 2026-12-25: bool como posicao do destaque
(mesma classe S-215).

_DestaqueIn.inicio/fim=true viravam posicao 1 inventada e o
sync gravava o destaque na posicao errada. Bool vira posicao
invalida (-1): o handler pula so o item corrompido (padrao
S-136/S-184), sem 422 derrubando o lote inteiro do sync e
sem gravar posicao inventada. Legitimo inalterado.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.main import _DestaqueIn  # noqa: E402


def _item(**kw):
    base = {"client_id": "a", "scope": "s", "texto": "t",
            "inicio": 3, "fim": 9}
    base.update(kw)
    return _DestaqueIn(**base)


def test_inicio_bool_vira_invalido():
    assert _item(inicio=True).inicio < 0
    assert _item(inicio=False).inicio < 0


def test_fim_bool_vira_invalido():
    assert _item(inicio=0, fim=True).fim <= 0
    assert _item(inicio=0, fim=False).fim <= 0


def test_legitimo_inalterado():
    d = _item()
    assert (d.inicio, d.fim) == (3, 9)
    d = _item(inicio=0, fim=1)
    assert (d.inicio, d.fim) == (0, 1)
