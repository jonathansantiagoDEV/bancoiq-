"""S-217 varredura 2026-12-25: concurso legado malformado no
cockpit (mesma classe S-211/S-215/S-216).

horasDia=true gravado no concurso_json virava meta de 1h
inventada no Hoje (float(True)=1.0) e preset em lista virava
o repr "['dpe-pb']" como preset efetivo. Bool/nao-texto vale
ausente: sem meta inventada, preset so texto. Legitimo igual.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.cockpit import _horas_dia_num, preset_efetivo  # noqa: E402


class _Q:
    def __init__(self, u):
        self._u = u

    def filter(self, *a):
        return self

    def first(self):
        return self._u


class _Db:
    def __init__(self, u):
        self._u = u

    def query(self, *a):
        return _Q(self._u)


class _U:
    def __init__(self, concurso):
        self.concurso_json = json.dumps(concurso)
        self.created_at = datetime(2026, 12, 25)


def test_horas_dia_bool_nao_vira_meta():
    assert _horas_dia_num({"horasDia": True}) is None
    assert _horas_dia_num({"horasDia": False}) is None


def test_horas_dia_legitimo_inalterado():
    assert _horas_dia_num({"horasDia": 3}) == 3.0
    assert _horas_dia_num({"horasDia": "2.5"}) == 2.5
    assert _horas_dia_num({"horasDia": [3]}) is None
    assert _horas_dia_num({}) is None


def test_preset_nao_texto_nao_vira_repr():
    db = _Db(_U({"preset": ["dpe-pb"], "nome": "Receita"}))
    assert preset_efetivo(db, "user:1") == ""
    db = _Db(_U({"preset": {"x": 1}, "nome": "Receita"}))
    assert preset_efetivo(db, "user:1") == ""


def test_preset_legitimo_inalterado():
    db = _Db(_U({"preset": "dpe-pb", "nome": "DPE"}))
    assert preset_efetivo(db, "user:1") == "dpe-pb"
    db = _Db(_U({"nome": "Receita"}))
    assert preset_efetivo(db, "user:1") == ""
