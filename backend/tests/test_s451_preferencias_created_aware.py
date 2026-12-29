"""S-451: User.created_at aware (Postgres timestamptz, classe
S-387/S-428/S-431) comparado com datetime naive na checagem de
conta legada derrubava o PUT /auth/preferencias com TypeError
(500) quando o concurso enviado trazia preset.

Aware normaliza para UTC ingenuo: conta antiga nao-principal
segue recebendo o 400 amigavel de preset (nunca 500).
"""
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s451-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, User  # noqa: E402
from app.schemas import PreferenciasIn  # noqa: E402


def test_created_at_aware_com_preset_e_400_nao_500():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    # primeira conta = principal sem ADMIN_EMAILS; a segunda, antiga
    # mas nao-principal, nao herda preset (S-415)
    db.add(User(email="principal@exemplo.com", password_hash="x"))
    user = User(email="antiga@exemplo.com", password_hash="x")
    db.add(user)
    db.commit()
    user.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data = PreferenciasIn(concurso={
        "nome": "Concurso X", "preset": "dpe-pb",
        "materias": ["Português"]})
    try:
        main.preferencias(data, user=user, db=db)
    except HTTPException as exc:
        assert exc.status_code == 400, exc.status_code
    else:
        raise AssertionError("preset em conta nao-principal tem que recusar")


if __name__ == "__main__":
    test_created_at_aware_com_preset_e_400_nao_500()
    print("S-451 OK")
