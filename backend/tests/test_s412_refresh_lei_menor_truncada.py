"""S-412: refresh com copia antiga truncada aceitava download
ainda menor (pior) e trocava a copia guardada por ele."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s412-")
os.environ["DATABASE_URL"]=f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
from app import main
from app.database import SessionLocal
from app.models import LegalText

def test_download_menor_que_truncada_nao_troca():
    entry = main.lei_seca.find_entry("lai")
    antiga = "Art. 1 " + ("texto guardado truncado " * 40)
    main.lei_seca.fetch_law_text = lambda *a, **k: "Art. 1 curto."
    db = SessionLocal()
    db.query(LegalText).delete()
    db.add(LegalText(owner_id=main.OWNER, key="lai",
                     url="https://www.planalto.gov.br/x",
                     content=antiga, last_error=""))
    db.commit()
    try:
        main._refresh_legal(db, entry)
        raise AssertionError("download menor devia recusar")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 502, exc
    row = db.query(LegalText).filter_by(key="lai").first()
    assert row.content == antiga, row.content[:80]
    db.close()

if __name__ == "__main__":
    test_download_menor_que_truncada_nao_troca(); print("S-412 OK")
