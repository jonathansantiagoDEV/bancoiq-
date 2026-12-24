"""S-151 (reauditoria leves): interior livre de estado/concurso sem teto.

CronometroIn.estado e PreferenciasIn.concurso tinham teto de chaves
(S-149), mas o interior era livre: estado absurdo era serializado
inteiro com json.dumps no handler antes da recusa amigavel >20000, e
concurso absurdo era varrido inteiro (materias/blocos/topicos com
str().strip() item a item) antes das truncagens. Tetos generosos no
schema (estado estimado >200 mil = 10x o handler; concurso >4 milhoes,
acima de qualquer corpo legitimo de 2 MB), preservando a recusa
amigavel do intermediario; legitimo nao muda.
"""
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s151", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)


class _Recusa:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        assert exc_type is not None and issubclass(exc_type, ValidationError), \
            "esperava ValidationError"
        return True


def test_estado_cronometro_absurdo_recusa_e_legitimo_passa():
    with _Recusa():
        schemas.CronometroIn(estado={"v": 1, "x": "y" * 300_000})
    with _Recusa():
        schemas.CronometroIn(estado={"v": 1, "lista": ["y" * 10_000] * 30})
    # intermediario (>20000, <=200 mil) segue p/ o 400 amigavel
    assert schemas.CronometroIn(estado={"v": 1, "x": "y" * 50_000}).estado
    ok = schemas.CronometroIn(estado={"v": 1, "rodando": True})
    assert ok.estado["rodando"] is True
    assert schemas.CronometroIn(estado=None).estado is None


def test_concurso_absurdo_recusa_e_legitimo_passa():
    with _Recusa():
        schemas.PreferenciasIn(concurso={"nome": "x" * 5_000_000})
    with _Recusa():
        schemas.PreferenciasIn(
            concurso={"materias": ["m" * 100_000] * 60})
    ok = schemas.PreferenciasIn(concurso={
        "nome": "DPE-PB", "materias": ["Portugues"],
        "blocos": [{"nome": "Gerais", "materias": [
            {"nome": "Portugues", "topicos": ["Crase"]}]}]})
    assert ok.concurso["nome"] == "DPE-PB"
    assert schemas.PreferenciasIn(concurso=None).concurso is None


def test_mini_app_422_gigante_200_legitimo():
    app = FastAPI()

    @app.put("/cronometro")
    def _cronometro(data: schemas.CronometroIn):
        return {"ok": data.estado is not None}

    client = TestClient(app, raise_server_exceptions=False)
    gigante = {"estado": {"v": 1, "x": "y" * 300_000}}
    assert client.put("/cronometro", json=gigante).status_code == 422
    legitimo = {"estado": {"v": 1, "rodando": True}}
    assert client.put("/cronometro", json=legitimo).status_code == 200
