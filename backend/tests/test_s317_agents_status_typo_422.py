"""S-317: GET /agents/tasks?status=pendng (typo) voltava lista
vazia silenciosa, parecendo fila vazia. Status fora do enum
conhecido -> 422; vazio segue listando tudo; caixa/espaco seguem
normalizados (S-283).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s317-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s317.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s317"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s317"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s317"}


def test_status_typo_recusa_422():
    for typo in ("pendng", "donee", "aberto", "pendingg"):
        r = client.get(f"/agents/tasks?status={typo}", headers=SPIDER)
        assert r.status_code == 422, (typo, r.status_code, r.text)


def test_status_conhecido_e_vazio_seguem_ok():
    for ok in ("pending", "claimed", "done", "blocked", "failed",
               " Pending ", ""):
        r = client.get(f"/agents/tasks?status={ok}", headers=SPIDER)
        assert r.status_code == 200, (ok, r.status_code, r.text)
        assert "tasks" in r.json(), r.text
