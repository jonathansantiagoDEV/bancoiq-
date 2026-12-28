"""S-390: claim de agents nao conferia o teto de attempts.

Tarefa pending com attempts ja no teto (legado/migracao/estado
inconsistente) era claimada de novo: attempts 3 -> 4, 5... sem
limite, nunca blocked. Attempts negativo (legado) tambem nunca
chegava ao teto: cada failed voltava pending por dezenas de
tentativas. Claim normal segue incrementando uma vez so e o
segundo claim segue 409 sem incrementar.
"""
import os, sys, tempfile, uuid
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s390-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s390"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s390"
from fastapi.testclient import TestClient  # noqa: E402
from app.agents import AgentTask  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s390"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s390"}


def _tarefa(attempts):
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s390-{uuid.uuid4().hex[:8]}",
        "type": "correction", "title": "x", "body": "y"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    db = SessionLocal()
    t = db.get(AgentTask, tid)
    t.attempts = attempts
    db.commit(); db.close()
    return tid


def _estado(tid):
    db = SessionLocal()
    t = db.get(AgentTask, tid)
    estado = (t.status, t.attempts)
    db.close()
    return estado


def test_pending_no_teto_nao_claima_nem_incrementa():
    tid = _tarefa(3)
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 409, r.text
    assert _estado(tid) == ("blocked", 3), _estado(tid)


def test_attempts_negativo_normaliza_na_primeira_tentativa():
    tid = _tarefa(-2)
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200, r.text
    assert r.json()["attempts"] == 1, r.json()


def test_claim_normal_incrementa_uma_vez():
    tid = _tarefa(0)
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200 and r.json()["attempts"] == 1, r.text
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 409, r.text
    assert _estado(tid) == ("claimed", 1), _estado(tid)


def test_ciclo_lease_vencido_ultima_tentativa_e_failed_bloqueia():
    tid = _tarefa(2)
    db = SessionLocal()
    t = db.get(AgentTask, tid)
    t.status = "claimed"; t.claimed_by = "spider"
    t.lease_expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit(); db.close()
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200 and r.json()["attempts"] == 3, r.text
    r = client.post(f"/agents/tasks/{tid}/responses", headers=SPIDER,
                    json={"result": "failed", "body": "ops"})
    assert r.status_code == 200 and r.json()["status"] == "blocked", r.text


if __name__ == "__main__":
    test_pending_no_teto_nao_claima_nem_incrementa()
    test_attempts_negativo_normaliza_na_primeira_tentativa()
    test_claim_normal_incrementa_uma_vez()
    test_ciclo_lease_vencido_ultima_tentativa_e_failed_bloqueia()
    print("S-390 OK")
