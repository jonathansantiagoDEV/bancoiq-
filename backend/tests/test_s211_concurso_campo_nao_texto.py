"""S-211 varredura 2026-12-24: concurso da conta sem campo nao-texto.

PUT /auth/preferencias convertia o interior livre do concurso com
str(): nome/cargo/banca/materia/topico em lista ou dict viravam
"['...']"/"{...}" gravados na conta (materia assim nao casa
disciplina nenhuma), preset em lista virava texto nao-vazio e
horasDia=true virava 1h inventada. Campo nao-texto vale vazio,
como S-204/S-205/S-209/S-210; concurso bom continua salvando.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _cliente(email):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/auth/registrar", json={
        "email": email, "senha": "senha-forte-123",
        "nome": "S211"})
    assert r.status_code in (200, 201), r.text
    token = r.json().get("token") or r.json().get("access_token")
    return c, {"Authorization": f"Bearer {token}"}


def test_concurso_campo_nao_texto_nao_grava_repr():
    c, h = _cliente("s211a@exemplo.com")
    # nome em lista nao e nome: recusa amigavel, nada gravado
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": ["Receita Federal"], "materias": ["Português"]}})
    assert r.status_code == 400, r.text
    # materia/topico/bloco nao-texto caem fora; o bom fica
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": "Receita Federal", "cargo": ["Analista"],
        "banca": {"nome": "FGV"}, "preset": ["dpe-pb"],
        "horasDia": True, "dataProva": ["2027-03-21"],
        "materias": [["Português"], "Direito Administrativo", 123],
        "blocos": [{"nome": ["Gerais"], "materias": [
            {"nome": "Português", "topicos": [["Crase"], "Concordância"]},
            ["Direito Administrativo"]]}]}})
    assert r.status_code == 200, r.text
    concurso = r.json()["concurso"]
    assert concurso["nome"] == "Receita Federal"
    assert concurso["cargo"] == "" and concurso["banca"] == ""
    assert concurso["preset"] == ""
    assert "horasDia" not in concurso
    assert concurso["dataProva"] == ""
    assert concurso["materias"] == ["Português"]
    assert concurso["blocos"] == [{"nome": "Edital", "materias": [
        {"nome": "Português", "topicos": ["Concordância"]}]}]


def test_concurso_bom_continua_salvando():
    c, h = _cliente("s211b@exemplo.com")
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": "DPE-PB", "cargo": "Técnico", "banca": "FCC",
        "dataProva": "2027-02-28", "horasDia": 3,
        "materias": ["Português", "Direito Administrativo"]}})
    assert r.status_code == 200, r.text
    concurso = r.json()["concurso"]
    assert concurso["nome"] == "DPE-PB"
    assert concurso["cargo"] == "Técnico" and concurso["banca"] == "FCC"
    assert concurso["dataProva"] == "2027-02-28"
    assert concurso["horasDia"] == 3
    assert concurso["materias"] == ["Português", "Direito Administrativo"]
