"""S-150 (reauditoria leves): valor livre e chave do /estado sem teto.

EstadoItemIn.valor era object cru e a chave de EstadoIn.itens str crua:
valor absurdo (corpo /estado aceita ate 40 MB) era serializado inteiro
com json.dumps no handler antes da recusa amigavel >400 mil, e chave
gigante era varrida inteira pela regex de _estado_chave_ok (real:
"bancoiq_" + ate 80 = 88 caracteres). Teto generoso de 10x no schema
(valor estimado >4 milhoes e chave >880 recusam 422), preservando a
recusa amigavel 400 do intermediario; legitimo nao muda.
"""
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s150", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)


class _Recusa:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        assert exc_type is not None and issubclass(exc_type, ValidationError), \
            "esperava ValidationError"
        return True


def test_valor_absurdo_recusa_e_legitimo_passa():
    with _Recusa():
        schemas.EstadoItemIn(valor="x" * 5_000_000)
    with _Recusa():
        schemas.EstadoItemIn(valor={"lista": ["x" * 100_000] * 60})
    # intermediario (>400 mil, <=4 milhoes) segue p/ o 400 amigavel
    assert schemas.EstadoItemIn(valor="x" * 500_000).valor
    ok = schemas.EstadoItemIn(valor={"tema": "escuro", "n": [1, 2, 3]})
    assert ok.valor["tema"] == "escuro"
    assert schemas.EstadoItemIn(valor=None).valor is None
    assert schemas.EstadoItemIn(valor=42).valor == 42


def test_chave_gigante_recusa_e_legitima_passa():
    with _Recusa():
        schemas.EstadoIn(itens={"bancoiq_" + "a" * 5000: {"valor": 1}})
    ok = schemas.EstadoIn(itens={"bancoiq_tema": {"valor": "escuro"}})
    assert ok.itens["bancoiq_tema"].valor == "escuro"
    # chave invalida curta segue ignorada pelo handler, nao 422
    assert schemas.EstadoIn(itens={"outra": {"valor": 1}}).itens


def test_mini_app_422_gigante_200_legitimo():
    app = FastAPI()

    @app.put("/estado")
    def _estado(data: schemas.EstadoIn):
        return {"itens": len(data.itens)}

    client = TestClient(app, raise_server_exceptions=False)
    gigante = {"itens": {"bancoiq_tema": {"valor": "x" * 5_000_000}}}
    assert client.put("/estado", json=gigante).status_code == 422
    legitimo = {"itens": {"bancoiq_tema": {"valor": "escuro"}}}
    assert client.put("/estado", json=legitimo).status_code == 200
