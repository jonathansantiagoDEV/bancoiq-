"""S-332: payload JSON nao-dict (lista/texto/numero) virava {} em
_payload e responder concluida a tarefa done com corpo vazio."""
import os, sys, tempfile, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s332-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-teste-s332-spider"
os.environ["AGENT_KEY_MENGAO"] = "chave-teste-s332-mengao"
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app, raise_server_exceptions=False)
M = {"x-agent-key": "chave-teste-s332-mengao"}
S = {"x-agent-key": "chave-teste-s332-spider"}

def test_payload_lista_nao_conclui_tarefa():
    r = client.post("/agents/tasks", headers=M, json={
        "idempotency_key": uuid.uuid4().hex, "type": "correction",
        "title": "s332", "body": "corpo", "priority": "normal"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    assert client.post(f"/agents/tasks/{tid}/claim", headers=S).status_code == 200
    for payload in (["done"], "done", 42, True):
        r = client.post(f"/agents/tasks/{tid}/responses", headers=S, json=payload)
        assert r.status_code == 422, (payload, r.text)
    r = client.get(f"/agents/tasks/{tid}", headers=M)
    assert r.json()["status"] == "claimed", r.text
    # criar com payload nao-dict tambem 422, sem criar nada
    r = client.post("/agents/tasks", headers=M, json=["x"])
    assert r.status_code == 422, r.text
