"""S-653: base_ativada legada em texto ("false" de coluna antiga
sem tipo forte) virava True no bool() do ORM: conta que nunca
ativou a base enxergava o acervo compartilhado (local-dev) em
owners_visiveis/status, como se tivesse ativado. S-641..S-644
sanearam as flags de questao no main; a do banco ficou.

So afirmativa explicita (true/1/sim pelo CAST p/ texto) ativa;
"false"/lixo/NULL segue desativada, sem apagar a linha.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s653-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, BancoUsuario  # noqa: E402
from app.services import banco  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    for dono in ("user:653a", "user:653b", "user:653c"):
        db.add(BancoUsuario(owner_id=dono, base_ativada=False))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE banco_usuario SET base_ativada='false'"
                          " WHERE owner_id='user:653a'"))
        conn.execute(text("UPDATE banco_usuario SET base_ativada=' sim '"
                          " WHERE owner_id='user:653b'"))
        conn.execute(text("UPDATE banco_usuario SET base_ativada='lixo'"
                          " WHERE owner_id='user:653c'"))
    db.expire_all()
    return db


def test_base_desativada_texto_nao_vaza():
    db = _db()
    assert banco.base_ativada(db, "user:653a") is False
    assert banco.owners_visiveis(db, "user:653a") == ["user:653a"]
    assert banco.status(db, "user:653a")["base_ativada"] is False


def test_base_ativada_texto_e_lixo():
    db = _db()
    assert banco.base_ativada(db, "user:653b") is True
    assert banco.owners_visiveis(db, "user:653b") == [
        "user:653b", banco.OWNER_BASE]
    assert banco.base_ativada(db, "user:653c") is False


if __name__ == "__main__":
    test_base_desativada_texto_nao_vaza()
    test_base_ativada_texto_e_lixo()
    print("S-653 OK")
