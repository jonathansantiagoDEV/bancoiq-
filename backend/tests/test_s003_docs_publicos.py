"""S-003 — /docs, /redoc e /openapi.json não podem ficar públicos.

Confirmado ao vivo em 2026-12-22: GET /docs e /openapi.json sem login
respondiam 200, expondo o mapa completo das rotas da API. Por padrão a
documentação interativa fica desligada; só liga com BANCOIQ_DOCS=1
explícito (dev local). /health continua público (keep-alive/Render).
Roda: python tests/test_s003_docs_publicos.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s003-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ.pop("BANCOIQ_DOCS", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_docs_publicos_desligados():
    c = TestClient(app)
    for rota in ("/docs", "/redoc", "/openapi.json"):
        r = c.get(rota)
        assert r.status_code == 404, f"{rota} respondeu {r.status_code}, esperado 404"


def test_health_continua_publico():
    c = TestClient(app)
    r = c.get("/health")
    assert r.status_code == 200, f"/health respondeu {r.status_code}"
