"""S-184: atualizadoEm absurdo corta, nao recusa a sincronia.

Contrato antigo (lote1 + _quando_sync no main.py): relogio
adiantado ou valor absurdo do aparelho e cortado em agora+5min
no handler, "nao trava a sincronia para sempre". O S-148 pos
faixa no schema (ms ate 9999-12-31) recusando 422 acima dela:
um item corrompido derrubava o lote inteiro do PUT /estado e
o front repetia o sync em loop (pilula venenosa), e o lote1
ficou vermelho no head.

Correcao: atualizadoEm (CronometroIn/EstadoItemIn) corta na
faixa do schema em vez de recusar; o handler segue cortando
em agora+5min. Os demais inteiros do S-148 (elapsed, meta,
duracao, quantidade) seguem recusando absurdo: sao escrita
unica, nao lote de sincronia.

schemas.py e importavel sozinho (pydantic); o teste importa o
modulo real do pacote e prova num mini-app FastAPI.
"""
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s184", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)

MS_9999 = 253402300799999


def test_absurdo_corta_na_faixa():
    assert schemas.CronometroIn(
        atualizadoEm=10 ** 18).atualizadoEm == MS_9999
    assert schemas.CronometroIn(
        atualizadoEm=10 ** 30).atualizadoEm == MS_9999
    assert schemas.EstadoItemIn(
        valor=1, atualizadoEm=-(10 ** 30)).atualizadoEm == -MS_9999
    # string numerica gigante corta sem converter inteiro
    assert schemas.CronometroIn(
        atualizadoEm="9" * 5000).atualizadoEm == MS_9999
    assert schemas.CronometroIn(
        atualizadoEm="-" + "9" * 5000).atualizadoEm == -MS_9999


def test_legitimo_nao_muda():
    assert schemas.CronometroIn(
        atualizadoEm=1766534400000).atualizadoEm == 1766534400000
    assert schemas.CronometroIn(atualizadoEm=0).atualizadoEm == 0
    assert schemas.EstadoItemIn(
        valor={"x": 1}, atualizadoEm=1766534400000).atualizadoEm == 1766534400000
    # tipo errado segue recusado (nao vira corte silencioso)
    try:
        schemas.CronometroIn(atualizadoEm="ontem")
    except ValidationError:
        pass
    else:
        raise AssertionError("atualizadoEm texto aceito")


def test_lote_estado_item_absurdo_nao_derruba_os_outros():
    app = FastAPI()

    @app.put("/estado")
    def estado(data: schemas.EstadoIn):
        return {"itens": {k: v.atualizadoEm
                          for k, v in data.itens.items()}}

    @app.put("/cronometro")
    def cronometro(data: schemas.CronometroIn):
        return {"atualizadoEm": data.atualizadoEm}

    cliente = TestClient(app)
    r = cliente.put("/estado", json={"itens": {
        "bancoiq_bom": {"valor": {"x": 1},
                        "atualizadoEm": 1766534400000},
        "bancoiq_corrompido": {"valor": {"y": 2},
                               "atualizadoEm": 10 ** 18}}})
    assert r.status_code == 200, r.text
    assert r.json()["itens"]["bancoiq_bom"] == 1766534400000
    assert r.json()["itens"]["bancoiq_corrompido"] == MS_9999
    r = cliente.put("/cronometro", json={
        "estado": {"v": 1}, "atualizadoEm": 10 ** 18})
    assert r.status_code == 200, r.text
    assert r.json()["atualizadoEm"] == MS_9999


def test_outros_inteiros_s148_seguem_recusando():
    try:
        schemas.AttemptIn(question_id=1, elapsed_seconds=10 ** 30)
    except ValidationError:
        pass
    else:
        raise AssertionError("elapsed absurdo aceito")
