"""S-316: reaprovacao apos reproved+reentrega caia na idempotencia
do S-160 (approved antigo em qualquer ponto do historico) e nao
gravava resposta/auditoria novas — a tarefa reentregue nunca era
aprovada de verdade no registro.

Correcao: idempotente so quando a ULTIMA auditoria ja e approved
sem entrega/reprovacao depois dela.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s316-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s316.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s316"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s316"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s316"}
SPIDER = {"x-agent-key": "chave-de-teste-spider-s316"}


def _entregar(tid, corpo):
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200, r.text
    r = client.post(f"/agents/tasks/{tid}/responses", headers=SPIDER,
                    json={"result": "done", "body": corpo})
    assert r.status_code == 200, r.text


def _auditorias(tid):
    r = client.get(f"/agents/tasks/{tid}", headers=MENGAO)
    assert r.status_code == 200, r.text
    return [h["body"] for h in r.json()["history"]
            if h["kind"] == "auditoria"]


def test_reaprovacao_grava_auditoria_nova():
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": uuid.uuid4().hex, "type": "correction",
        "title": "tarefa s316", "body": "corpo", "priority": "normal"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    _entregar(tid, "primeira entrega")
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "approved", "body": "ok v1"})
    assert r.status_code == 200, r.text
    # reprovacao depois da aprovacao devolve p/ fila; reentrega nova
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "reproved", "body": "regressao"})
    assert r.status_code == 200, r.text
    _entregar(tid, "segunda entrega")
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "approved", "body": "ok v2"})
    assert r.status_code == 200, r.text
    aud = _auditorias(tid)
    assert aud == ["approved: ok v1", "reproved: regressao",
                   "approved: ok v2"], aud
    # approved repetido sem nada depois segue idempotente (S-160)
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "approved", "body": "ok v2 de novo"})
    assert r.status_code == 200, r.text
    assert _auditorias(tid) == aud
