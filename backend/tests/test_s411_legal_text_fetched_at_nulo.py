"""S-411: LegalText com fetched_at NULL (legado) derrubava
GET /lei-seca/{key} com TypeError na comparacao de vencimento
(500) em vez de servir a copia guardada."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s411-")
os.environ["DATABASE_URL"]=f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
from fastapi.testclient import TestClient
from app import main
from app.database import SessionLocal
from app.main import app
from app.models import LegalText
client = TestClient(app, raise_server_exceptions=False)

def test_fetched_at_nulo_serve_copia():
    main.lei_seca.fetch_law_text = lambda *a, **k: (_ for _ in ()).throw(
        ValueError("fonte fora do ar"))
    if hasattr(main, "_refresh_automatico_em"):
        main._refresh_automatico_em.clear()
    # tabela legada: fetched_at anulavel (catalogo/MCP ja tratam None)
    from sqlalchemy import text as _sql
    from app.database import engine as _eng
    with _eng.begin() as _c:
        _c.execute(_sql("DROP TABLE IF EXISTS legal_texts"))
        _c.execute(_sql("CREATE TABLE legal_texts (id INTEGER PRIMARY KEY,"
                        " owner_id VARCHAR(120), key VARCHAR(80),"
                        " url VARCHAR(500), content TEXT,"
                        " fetched_at DATETIME, last_error TEXT)"))
    with _eng.begin() as _c:
        _c.execute(_sql(
            "INSERT INTO legal_texts (owner_id,key,url,content,"
            "fetched_at,last_error) VALUES (:o,'lai',"
            "'https://www.planalto.gov.br/x',:ct,NULL,'')"),
            {"o": main.OWNER,
             "ct": "Art. 1 Texto guardado da lei.\n"
                   "Art. 47 Texto final guardado."})
    r = client.get("/lei-seca/lai")
    assert r.status_code == 200, (r.status_code, r.text)
    assert "Texto final guardado" in r.json()["text"], r.json()
    assert r.json()["fetched_at"] is None, r.json()

if __name__ == "__main__":
    test_fetched_at_nulo_serve_copia(); print("S-411 OK")
