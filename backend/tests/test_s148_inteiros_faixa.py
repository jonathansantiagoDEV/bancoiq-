"""S-148 (reauditoria leves): inteiros de entrada sem faixa.

elapsed_seconds (AttemptIn), meta_segundos/pausas_segundos
(sessoes de estudo), duracao_segundos (SimuladoIn), quantidade
(GerarQuestoesIn) e atualizadoEm (CronometroIn/EstadoItemIn) eram
int crus no schemas.py. Os servicos ja cortam o valor gravado
(elapsed 0..86400, meta 0..43200, pausas 0..bruto, duracao do
simulado 5..10800, quantidade recusada fora de 1..20,
atualizadoEm cortado em agora+5min), mas inteiro absurdo era
parseado/convertido inteiro antes desse corte amigavel.

Correcao no padrao dos tetos anteriores: faixa generosa de 10x o
corte do servico (atualizadoEm: ate 9999-12-31 em ms), simetrica
para preservar o corte amigavel de negativo/intermediario;
absurdo recusa 422 no schema. Legitimo nao muda.

schemas.py e importavel sozinho (pydantic); o teste importa o
modulo real do pacote e prova a imposicao num mini-app FastAPI.
"""
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s148", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)

GIGANTE = 10 ** 30


class _Recusa:
    """pytest.raises minimo (venv-backend nao tem pytest)."""

    def __enter__(self):
        return self

    def __exit__(self, tipo, exc, tb):
        assert tipo is not None and issubclass(tipo, ValidationError), exc
        return True
MS_9999 = 253402300799999


def test_segundos_com_faixa_generosa():
    # legitimo e intermediario (corte do servico) seguem aceitos
    assert schemas.AttemptIn(
        question_id=1, elapsed_seconds=86400).elapsed_seconds == 86400
    assert schemas.AttemptIn(
        question_id=1, elapsed_seconds=864000).elapsed_seconds == 864000
    assert schemas.AttemptIn(
        question_id=1, elapsed_seconds=-5).elapsed_seconds == -5
    assert schemas.SessaoEstudoIniciarIn(
        meta_segundos=432000).meta_segundos == 432000
    assert schemas.SessaoEstudoEncerrarIn(
        pausas_segundos=432000).pausas_segundos == 432000
    assert schemas.SimuladoIn(
        duracao_segundos=108000).duracao_segundos == 108000
    assert schemas.GerarQuestoesIn(quantidade=200).quantidade == 200
    assert schemas.GerarQuestoesIn(quantidade=21).quantidade == 21
    # absurdo recusa no schema, antes do servico
    with _Recusa():
        schemas.AttemptIn(question_id=1, elapsed_seconds=GIGANTE)
    with _Recusa():
        schemas.AttemptIn(question_id=1, elapsed_seconds=-GIGANTE)
    with _Recusa():
        schemas.SessaoEstudoIniciarIn(meta_segundos=GIGANTE)
    with _Recusa():
        schemas.SessaoEstudoEncerrarIn(pausas_segundos=GIGANTE)
    with _Recusa():
        schemas.SimuladoIn(duracao_segundos=GIGANTE)
    with _Recusa():
        schemas.GerarQuestoesIn(quantidade=GIGANTE)


def test_atualizado_em_com_faixa():
    # ms real e relogio adiantado plausivel seguem aceitos (o corte
    # agora+5min do handler continua valendo)
    assert schemas.CronometroIn(
        atualizadoEm=1766534400000).atualizadoEm == 1766534400000
    assert schemas.CronometroIn(atualizadoEm=MS_9999).atualizadoEm == MS_9999
    assert schemas.EstadoItemIn(
        valor=1, atualizadoEm=MS_9999).atualizadoEm == MS_9999
    # S-184: atualizadoEm absurdo corta na faixa em vez de
    # recusar (carimbo de sincronia; recusar derrubava o lote
    # do /estado em loop). Demais inteiros seguem recusando.
    assert schemas.CronometroIn(
        atualizadoEm=GIGANTE).atualizadoEm == MS_9999
    assert schemas.EstadoItemIn(
        valor=1, atualizadoEm=-GIGANTE).atualizadoEm == -MS_9999


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    app = FastAPI()

    @app.post("/attempts")
    def attempts(data: schemas.AttemptIn):
        return {"elapsed_seconds": data.elapsed_seconds}

    @app.post("/sessoes-estudo/iniciar")
    def iniciar(data: schemas.SessaoEstudoIniciarIn):
        return {"meta_segundos": data.meta_segundos}

    cliente = TestClient(app)
    ok = cliente.post("/attempts", json={
        "question_id": 1, "elapsed_seconds": 42})
    assert ok.status_code == 200 and ok.json() == {"elapsed_seconds": 42}
    gigante = cliente.post("/attempts", json={
        "question_id": 1, "elapsed_seconds": GIGANTE})
    assert gigante.status_code == 422
    ok = cliente.post("/sessoes-estudo/iniciar", json={
        "meta_segundos": 10800})
    assert ok.status_code == 200 and ok.json() == {"meta_segundos": 10800}
    gigante = cliente.post("/sessoes-estudo/iniciar", json={
        "meta_segundos": GIGANTE})
    assert gigante.status_code == 422
