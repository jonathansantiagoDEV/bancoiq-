"""Lote S-066+: entrada invalida nao derruba tela (cobranca 6 itens).

S-066: cockpit float(horasDia) sem try — conta com horasDia
invalido/infinito no concurso_json derrubava o Hoje com 500,
embora meta_minutos logo abaixo ja tratasse o mesmo valor.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import cockpit  # noqa: E402


def test_s066_horas_legitimas_continuam():
    assert cockpit._horas_dia_num({"horasDia": 3}) == 3.0
    assert cockpit._horas_dia_num({"horasDia": "2.5"}) == 2.5
    assert cockpit._horas_dia_num({}) is None
    assert cockpit._horas_dia_num({"horasDia": 0}) is None


def test_s066_horas_invalidas_nao_derrubam():
    for valor in ("abc", "3h", float("inf"), float("nan"), [3], {"h": 3}, -2, 999):
        assert cockpit._horas_dia_num({"horasDia": valor}) is None, valor


# S-067: preferencias concurso com conteiner nao-lista -> 500
def test_s067_preferencias_conteiner_invalido_nao_500():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/auth/registrar", json={
        "email": "s067@exemplo.com", "senha": "senha-forte-123",
        "nome": "S067"})
    assert r.status_code in (200, 201), r.text
    token = r.json().get("token") or r.json().get("access_token")
    h = {"Authorization": f"Bearer {token}"}
    for concurso in (
            {"nome": "X", "materias": 123},
            {"nome": "X", "materias": "Português"},
            {"nome": "X", "materias": ["Português"], "blocos": 123},
            {"nome": "X", "materias": ["Português"], "blocos": {"a": 1}},
            {"nome": "X", "materias": ["Português"],
             "blocos": [{"nome": "B", "materias": 123}]},
            {"nome": "X", "materias": ["Português"],
             "blocos": [{"nome": "B", "materias": [
                 {"nome": "Português", "topicos": 123}]}]}):
        r = c.put("/auth/preferencias", json={"concurso": concurso}, headers=h)
        assert r.status_code in (200, 400), (concurso, r.status_code, r.text)
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": "X", "materias": ["Português"],
        "blocos": [{"nome": "B", "materias": [
            {"nome": "Português", "topicos": ["Crase"]}]}]}})
    assert r.status_code == 200, r.text


# S-068: MCP method nao-string -> 500
def test_s068_mcp_method_nao_string_400():
    import json as _json
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.database import Base, SessionLocal, engine
    from app import models  # noqa: F401
    from app.mcp_connector import router
    from app.models import User
    from app.services import auth as auth_svc
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    u = User(email="s068@exemplo.com", name="S068", password_hash="x",
             concurso_json=_json.dumps({"nome": "X", "materias": ["Português"]}))
    db.add(u); db.commit(); db.refresh(u)
    token, _ = auth_svc.criar_sessao(db, u)
    db.close()
    app = FastAPI(); app.include_router(router)
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/mcp/chaves", json={"nome": "IA"},
               headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    chave = r.json()["chave"]
    for metodo in (123, ["tools/list"], {"x": 1}, True):
        r = c.post("/mcp", headers={"Authorization": f"Bearer {chave}"},
                   json={"jsonrpc": "2.0", "id": 1, "method": metodo,
                         "params": {}})
        assert r.status_code == 400, (metodo, r.status_code, r.text)
        assert "error" in r.json()
    r = c.post("/mcp", headers={"Authorization": f"Bearer {chave}"},
               json={"jsonrpc": "2.0", "id": 1, "method": "tools/list",
                     "params": {}})
    assert r.status_code == 200, r.text


# S-069: validar_mapa conteiner fora do formato (IA) -> excecao crua
def test_s069_validar_mapa_conteiner_invalido():
    from app.services import edital_verticalizado as ev
    for bruto in ({"blocos": 123}, {"concurso": "X", "blocos": []},
                  [1, 2], {"blocos": [{"nome": "B", "materias": 123}]},
                  {"blocos": [{"nome": "B", "materias": [
                      {"nome": "Português", "topicos": 123}]}]}):
        mapa, _avisos = ev.validar_mapa(bruto, "Português Crase")
        assert mapa["materias"] == [] or mapa["materias"] == ["Português"], mapa
