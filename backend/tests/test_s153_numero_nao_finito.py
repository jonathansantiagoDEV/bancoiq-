"""S-153 (reauditoria leves): numero nao-finito no interior livre.

O parser JSON do Python aceita NaN/Infinity/-Infinity (nao sao JSON
valido). Nos dicts livres (EstadoItemIn.valor, CronometroIn.estado,
PreferenciasIn.concurso) esse numero era gravado com json.dumps, que
emite NaN/Infinity crus, e voltava na leitura como corpo que o
JSON.parse do navegador recusa: a sincronia da conta quebrava de
forma persistente a partir de um unico PUT. O validador compartilhado
(_recusar_se_absurdo) passa a recusar float nao-finito em qualquer
profundidade; numero legitimo (inclusive grande) nao muda.
"""
import importlib.util
import math
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s153", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)


class _Recusa:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        assert exc_type is not None and issubclass(exc_type, ValidationError), \
            "esperava ValidationError"
        return True


def test_valor_estado_nao_finito_recusa():
    for ruim in (math.nan, math.inf, -math.inf):
        with _Recusa():
            schemas.EstadoItemIn(valor=ruim)
        with _Recusa():
            schemas.EstadoItemIn(valor={"a": [1, {"b": ruim}]})
    # legitimo nao muda, inclusive float grande e inteiro gigante
    assert schemas.EstadoItemIn(valor=1.5).valor == 1.5
    assert schemas.EstadoItemIn(valor={"a": [1e308, -0.0]}).valor == {
        "a": [1e308, -0.0]}
    assert schemas.EstadoItemIn(valor=10 ** 30).valor == 10 ** 30


def test_estado_cronometro_e_concurso_nao_finito_recusa():
    with _Recusa():
        schemas.CronometroIn(estado={"restante": math.nan})
    with _Recusa():
        schemas.PreferenciasIn(concurso={"horasDia": math.inf})
    assert schemas.CronometroIn(estado={"restante": 90}).estado == {
        "restante": 90}
    assert schemas.PreferenciasIn(
        concurso={"horasDia": 3}).concurso == {"horasDia": 3}


def test_mini_app_422_nan_cru_200_legitimo():
    app = FastAPI()

    @app.exception_handler(RequestValidationError)
    async def _validacao(request, exc):
        return JSONResponse(
            {"detail": schemas.detalhe_validacao_seguro(exc.errors())},
            status_code=422)

    @app.put("/estado")
    def _estado(data: schemas.EstadoIn):
        return {"ok": True}

    client = TestClient(app, raise_server_exceptions=False)
    for cru in ("NaN", "Infinity", "-Infinity"):
        corpo = ('{"itens":{"bancoiq_x":{"valor":{"n":' + cru +
                 '},"atualizadoEm":1}}}')
        assert client.put(
            "/estado", content=corpo,
            headers={"content-type": "application/json"}
        ).status_code == 422, cru
    assert client.put("/estado", json={
        "itens": {"bancoiq_x": {"valor": {"n": 1.5}, "atualizadoEm": 1}}
    }).status_code == 200


def test_main_registra_handler_seguro():
    fonte = (APP / "main.py").read_text(encoding="utf-8")
    assert "detalhe_validacao_seguro(exc.errors())" in fonte
    assert "RequestValidationError" in fonte
