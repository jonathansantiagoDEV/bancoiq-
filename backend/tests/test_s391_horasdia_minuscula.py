"""S-391: horasDia em caixa diferente era ignorado/zerado.

Cliente/legado gravando "horasdia" (tudo minusculo) perdia a meta:
PUT /auth/preferencias descartava o campo e o Hoje
(_horas_dia_num) lia so "horasDia" exato. Idem valor texto com
virgula decimal pt-BR ("2,5"): float() falhava e a meta zerava.
Canonico valido segue vencendo o alias; invalido nao inventa meta.
"""
import os, sys, tempfile, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s391-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.services.cockpit import _horas_dia_num  # noqa: E402


def test_leitura_aceita_minuscula_e_virgula():
    assert _horas_dia_num({"horasdia": 3}) == 3.0
    assert _horas_dia_num({"horasdia": "2,5"}) == 2.5
    assert _horas_dia_num({"horasDia": "2,5"}) == 2.5
    assert _horas_dia_num({"horasDia": 3, "horasdia": 5}) == 3.0
    assert _horas_dia_num({"horasDia": "lixo", "horasdia": 4}) == 4.0
    assert _horas_dia_num({"horasdia": True}) is None
    assert _horas_dia_num({"horasdia": 0}) is None
    assert _horas_dia_num({"horasdia": 25}) is None


def test_preferencias_grava_canonico_a_partir_da_minuscula():
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/auth/registrar", json={
        "email": f"s391-{uuid.uuid4().hex[:8]}@exemplo.com",
        "senha": "senha-forte-123", "nome": "S391"})
    assert r.status_code in (200, 201), r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": "Receita Federal", "materias": ["Português"],
        "horasdia": "2,5"}})
    assert r.status_code == 200, r.text
    assert r.json()["concurso"]["horasDia"] == 2.5, r.json()["concurso"]
    # teto de gravacao segue 24 (comportamento anterior preservado)
    r = c.put("/auth/preferencias", headers=h, json={"concurso": {
        "nome": "Receita Federal", "materias": ["Português"],
        "horasDia": 30}})
    assert r.status_code == 200, r.text
    assert r.json()["concurso"]["horasDia"] == 24, r.json()["concurso"]


if __name__ == "__main__":
    test_leitura_aceita_minuscula_e_virgula()
    test_preferencias_grava_canonico_a_partir_da_minuscula()
    print("S-391 OK")
