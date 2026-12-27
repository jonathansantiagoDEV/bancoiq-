"""S-283: agents sem strip/caixa em status/verdict/result/type/priority.

" approved " dava 422, status=Pending voltava vazio (parecia fila
vazia) e type/priority com espaco idem. Enum fechado continua:
valor fora da lista segue 422.
"""
import os, sys, tempfile, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s283-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s283"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s283"
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s283"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s283"}

def test_caixa_e_espaco_normalizam():
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s283-{uuid.uuid4().hex[:8]}",
        "type": " Correction ", "priority": " HIGH ",
        "title": "x", "body": "y"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    assert r.json()["type"] == "correction" and r.json()["priority"] == "high"
    r = client.get("/agents/tasks?status= Pending ", headers=SPIDER)
    assert r.status_code == 200 and any(t["id"] == tid for t in r.json()["tasks"]), r.text
    assert client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER).status_code == 200
    r = client.post(f"/agents/tasks/{tid}/responses", headers=SPIDER,
                    json={"result": " Done ", "body": "feito"})
    assert r.status_code == 200 and r.json()["status"] == "done", r.text
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": " Approved ", "body": "ok"})
    assert r.status_code == 200, r.text

def test_fora_do_enum_segue_422():
    # S-317: status fora do enum nao volta mais vazio silencioso
    r = client.get("/agents/tasks?status=voando", headers=SPIDER)
    assert r.status_code == 422, r.text
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s283-{uuid.uuid4().hex[:8]}", "type": "voando"})
    assert r.status_code == 422, r.text
