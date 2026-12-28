"""S-413: request_id >64 era truncado em silencio (mesma classe
do S-266 na idempotency_key): ids que so diferem depois do 64o
caractere colidiam no rastreio."""
import os, sys, tempfile, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s413-")
os.environ["DATABASE_URL"]=f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s413"
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app, raise_server_exceptions=False)
H = {"x-agent-key": "chave-de-teste-mengao-s413"}

def test_request_id_longo_422():
    r = client.post("/agents/tasks", headers=H, json={
        "idempotency_key": f"s413-{uuid.uuid4().hex[:8]}",
        "type": "correction", "title": "x", "body": "y",
        "request_id": "r" * 65})
    assert r.status_code == 422, (r.status_code, r.text)

def test_request_id_no_limite_ok():
    rid = "r" * 64
    r = client.post("/agents/tasks", headers=H, json={
        "idempotency_key": f"s413-{uuid.uuid4().hex[:8]}",
        "type": "correction", "title": "x", "body": "y",
        "request_id": rid})
    assert r.status_code == 201 and r.json()["request_id"] == rid, r.text

if __name__ == "__main__":
    test_request_id_longo_422(); test_request_id_no_limite_ok()
    print("S-413 OK")
