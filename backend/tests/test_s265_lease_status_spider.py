"""S-265: status do pedido Spider nao expirava lease morto.

legal_spider_status lia a tarefa e mapeava o status cru sem chamar
agents._expirar: claim morto ficava "gerando" para sempre nessa tela
(so as rotas /agents expiravam). Irmao: _expirar filtrava
lease_expires_at IS NOT NULL, entao claimed com lease NULL nunca
expirava. Regra: GET status expira antes de ler; claimed+NULL vale
vencido. attempts<3 volta "enviado" (pending), attempts=3 "erro"
(blocked); claim vivo segue "gerando".
"""
import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s265-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.agents import AgentTask  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
r = client.post("/auth/registrar", json={
    "email": f"s265-{uuid.uuid4().hex[:8]}@exemplo.com", "senha": "senha-forte-123",
    "nome": "S265"})
assert r.status_code in (200, 201), r.text
H = {"Authorization": f"Bearer {r.json()['token']}"}
USER_ID = r.json()["usuario"]["id"]


def _pedido(chave, attempts, lease):
    db = SessionLocal()
    t = AgentTask(
        sender="site-spider-gerador", idempotency_key=chave,
        type="question", title="Gerar questoes Spider",
        status="claimed", claimed_by="spider", attempts=attempts,
        lease_expires_at=lease,
        body=json.dumps({"kind": "gerar_questoes_lei",
                         "user_id": USER_ID, "lei": "cf88",
                         "titulo": "CF", "articles": "art. 5",
                         "quantidade": 5}))
    db.add(t)
    db.commit()
    db.refresh(t)
    tid = t.id
    db.close()
    return tid


def _estado(tid):
    r = client.get(f"/lei-seca/questoes/spider/{tid}", headers=H)
    assert r.status_code == 200, r.text
    return r.json()["estado"]


def _status_cru(tid):
    db = SessionLocal()
    s = db.get(AgentTask, tid).status
    db.close()
    return s


def test_lease_vencido_volta_enviado():
    tid = _pedido(f"s265-vencido-{uuid.uuid4().hex[:8]}", 1,
                  datetime.utcnow() - timedelta(minutes=1))
    assert _estado(tid) == "enviado"
    assert _status_cru(tid) == "pending"


def test_lease_vencido_teto_vira_erro():
    tid = _pedido(f"s265-teto-{uuid.uuid4().hex[:8]}", 3,
                  datetime.utcnow() - timedelta(minutes=1))
    assert _estado(tid) == "erro"
    assert _status_cru(tid) == "blocked"


def test_claimed_lease_null_expira():
    tid = _pedido(f"s265-null-{uuid.uuid4().hex[:8]}", 1, None)
    assert _estado(tid) == "enviado"
    assert _status_cru(tid) == "pending"


def test_claim_vivo_segue_gerando():
    tid = _pedido(f"s265-vivo-{uuid.uuid4().hex[:8]}", 1,
                  datetime.utcnow() + timedelta(minutes=5))
    assert _estado(tid) == "gerando"
    assert _status_cru(tid) == "claimed"


if __name__ == "__main__":
    test_lease_vencido_volta_enviado()
    test_lease_vencido_teto_vira_erro()
    test_claimed_lease_null_expira()
    test_claim_vivo_segue_gerando()
    print("S-265 OK")
