"""S-212 varredura 2026-12-24: API de agentes sem campo nao-texto.

POST /agents/tasks convertia com str(): idempotency_key em lista
criava tarefa com chave "['x']", title/body em lista/dict gravavam o
repr e schema_version=true/1.5 virava 1. Respond/audit idem no body
(o respond do Spider gerador entrega JSON em texto; dict cru nao pode
virar repr gravado). Campo nao-texto vale vazio, como S-204..S-211;
tarefa boa continua o ciclo criar/claim/respond/audit.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s212-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s212"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s212"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s212"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s212"}


def test_criar_campo_nao_texto_nao_grava_repr():
    # idempotency_key em lista nao e chave: 422, nada criado
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": ["s212"], "title": "x", "body": "y"})
    assert r.status_code == 422, r.text
    # schema_version bool/float nao e versao: 422
    for sv in (True, 1.5):
        r = client.post("/agents/tasks", headers=MENGAO, json={
            "idempotency_key": f"s212-sv-{uuid.uuid4().hex[:8]}",
            "schema_version": sv, "title": "x", "body": "y"})
        assert r.status_code == 422, (sv, r.text)
    # title/body/request_id nao-texto valem vazios; o bom fica
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s212-{uuid.uuid4().hex[:8]}",
        "type": ["correction"], "priority": {"p": "high"},
        "title": ["Titulo"], "body": {"questions": []},
        "request_id": ["abc"]})
    assert r.status_code == 201, r.text
    tarefa = r.json()
    assert tarefa["title"] == "" and tarefa["body"] == ""
    assert tarefa["type"] == "correction"
    assert tarefa["priority"] == "normal"
    assert tarefa["request_id"] and "[" not in tarefa["request_id"]
    print("test_criar_campo_nao_texto_nao_grava_repr OK")


def test_respond_e_audit_body_nao_texto_nao_grava_repr():
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s212b-{uuid.uuid4().hex[:8]}",
        "title": "Boa", "body": "corpo bom"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    assert client.post(f"/agents/tasks/{tid}/claim",
                       headers=SPIDER).status_code == 200
    r = client.post(f"/agents/tasks/{tid}/responses", headers=SPIDER,
                    json={"result": ["done"], "body": {"questions": [1]}})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "done"
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "approved", "body": ["ok"]})
    assert r.status_code == 200, r.text
    hist = client.get(f"/agents/tasks/{tid}", headers=SPIDER).json()["history"]
    corpos = [h["body"] for h in hist]
    assert corpos[0] == "", corpos
    assert corpos[1] == "approved: ", corpos
    print("test_respond_e_audit_body_nao_texto_nao_grava_repr OK")


if __name__ == "__main__":
    test_criar_campo_nao_texto_nao_grava_repr()
    test_respond_e_audit_body_nao_texto_nao_grava_repr()
    print("S-212 OK")
