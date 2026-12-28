"""S-399: catalogo da lei seca dizia CF de Constitucional nao baixada.

cf88 e cf88-b compartilham a MESMA linha guardada (chave canonica
cf88, _legal_row); o GET /lei-seca/{key} ja resolvia assim, mas o
catalogo GET /lei-seca procurava rows["cf88-b"] cru: downloaded=
False, fetched_at=None e url do catalogo mesmo com a CF guardada.
A tela mostrava a norma como nao baixada e podia disparar refresh
a toa. O MCP ja tratava (texto_disponivel da cf88-b pela cf88).
"""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s399-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LegalText  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _topicos():
    r = client.get("/lei-seca")
    assert r.status_code == 200, r.text
    return [t for g in r.json() for t in g["topics"]]


def test_cf88b_herda_baixada_fetched_e_url_da_cf88():
    db = SessionLocal()
    db.add(LegalText(owner_id="local-dev", key="cf88",
                     url="https://www.planalto.gov.br/cf-guardada.htm",
                     content="Art. 1 texto guardado da Constituicao.",
                     fetched_at=datetime(2026, 12, 20, 10, 0)))
    db.commit()
    db.close()
    por_chave = {}
    for t in _topicos():
        por_chave.setdefault(t["key"], []).append(t)
    assert por_chave["cf88"] and all(
        t["downloaded"] for t in por_chave["cf88"]), por_chave["cf88"]
    (cf88b,) = por_chave["cf88-b"]
    assert cf88b["downloaded"] is True, cf88b
    assert cf88b["fetched_at"] == "2026-12-20T10:00:00", cf88b
    assert cf88b["url"] == "https://www.planalto.gov.br/cf-guardada.htm", cf88b
    # norma sem copia continua nao baixada, sem fetched inventado
    (cdc,) = por_chave["cdc"]
    assert cdc["downloaded"] is False and cdc["fetched_at"] is None, cdc


if __name__ == "__main__":
    test_cf88b_herda_baixada_fetched_e_url_da_cf88()
    print("S-399 OK")
