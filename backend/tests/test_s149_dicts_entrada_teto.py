"""S-149 (reauditoria leves): dicts de entrada sem teto de chaves.

CronometroIn.estado e PreferenciasIn.concurso eram dict crus: dict
com dezenas de milhares de chaves era parseado inteiro antes da
recusa/corte amigavel do handler (cronometro: serializado >20000
recusa 400; concurso: handler so le ~8 chaves conhecidas e trunca
o resto). Uso real: estado do cronometro tem poucas chaves (v + tempos)
e concurso ~8 chaves. Teto generoso de chaves no schema (estado 200,
concurso 100), preservando a recusa amigavel do intermediario;
absurdo recusa 422. Legitimo nao muda. UsuarioOut.concurso e saida
e nao ganha teto (leitura de legado intacta).
"""
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s149", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)


class _Recusa:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        assert exc_type is not None and issubclass(exc_type, ValidationError), \
            "esperava ValidationError"
        return True


def _gigante(n):
    return {f"k{i}": i for i in range(n)}


def test_estado_gigante_recusa_e_legitimo_passa():
    with _Recusa():
        schemas.CronometroIn(estado=_gigante(5000))
    ok = schemas.CronometroIn(estado={"v": 1, "segundos": 60})
    assert ok.estado["v"] == 1
    assert schemas.CronometroIn(estado=None).estado is None
    # intermediario (<=200 chaves) segue para a recusa amigavel do handler
    assert schemas.CronometroIn(estado=_gigante(150)).estado is not None


def test_concurso_gigante_recusa_e_legitimo_passa():
    with _Recusa():
        schemas.PreferenciasIn(concurso=_gigante(5000))
    ok = schemas.PreferenciasIn(concurso={
        "nome": "DPE-PB", "cargo": "Tecnico", "materias": ["Portugues"]})
    assert ok.concurso["nome"] == "DPE-PB"
    assert schemas.PreferenciasIn(concurso=None).concurso is None


def test_mini_app_422_gigante_200_legitimo():
    app = FastAPI()

    @app.put("/cronometro")
    def _c(data: schemas.CronometroIn):
        return {"ok": True}

    @app.put("/preferencias")
    def _p(data: schemas.PreferenciasIn):
        return {"ok": True}

    cli = TestClient(app, raise_server_exceptions=False)
    assert cli.put("/cronometro", json={"estado": _gigante(5000)}).status_code == 422
    assert cli.put("/cronometro", json={"estado": {"v": 1}}).status_code == 200
    assert cli.put("/preferencias", json={"concurso": _gigante(5000)}).status_code == 422
    assert cli.put("/preferencias", json={"concurso": {"nome": "X"}}).status_code == 200
