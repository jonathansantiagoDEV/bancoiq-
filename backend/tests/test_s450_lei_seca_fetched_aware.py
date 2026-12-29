"""S-450: LegalText.fetched_at aware (Postgres timestamptz,
classe S-387/S-428/S-431; o S-411 so tratou NULL) comparado com
utcnow() naive na conta de copia vencida derrubava o
GET /lei-seca/{key} com TypeError (500).

Aware normaliza para UTC ingenuo: copia recente em -03:00 sai
sem refresh; copia vencida segue vencida (refresh tentado e, sem
fonte, a copia guardada sai com aviso).
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s450-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, LegalText  # noqa: E402

_REQ = SimpleNamespace(headers={}, client=SimpleNamespace(host="127.0.0.1"))


def _db(fetched_aware):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    db.add(LegalText(
        owner_id=main.OWNER, key="lai",
        url="https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm",
        content="Art. 1 Texto da norma.\nArt. 47 Fim da norma.",
        fetched_at=datetime.utcnow()))
    db.commit()
    db.query(LegalText).one().fetched_at = fetched_aware
    return db


def test_fetched_aware_recente_entrega_copia():
    fuso = timezone(timedelta(hours=-3))
    fetched = (datetime.now(timezone.utc)
               - timedelta(days=1)).astimezone(fuso)
    out = main.legal_text("lai", _REQ, db=_db(fetched))
    assert "Art. 47" in out["text"], out


def test_fetched_aware_vencido_tenta_refresh_e_mantem_copia():
    fetched = datetime.now(timezone.utc) - timedelta(days=30)
    original = main._refresh_legal_automatico

    def _sem_fonte(db, entry):
        raise HTTPException(503, "fonte fora")

    main._refresh_legal_automatico = _sem_fonte
    try:
        out = main.legal_text("lai", _REQ, db=_db(fetched))
    finally:
        main._refresh_legal_automatico = original
    assert "Art. 47" in out["text"] and out["warning"], out


if __name__ == "__main__":
    test_fetched_aware_recente_entrega_copia()
    test_fetched_aware_vencido_tenta_refresh_e_mantem_copia()
    print("S-450 OK")
