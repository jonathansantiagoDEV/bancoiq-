"""v17.17f: conta logada sem concurso salvo nasce DPE-PB.

Concurso próprio salvo (ex.: INSS) continua genérico/explícito e não é
reescrito; visitante sem preset continua genérico. SQLite temporário.
Roda: python tests/test_v1717f_preset.py
"""
import json
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-v1717f-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402,F401
from app.models import User  # noqa: E402
from app.services import cockpit  # noqa: E402


def _user(db, email, concurso=None):
    u = User(email=email, name="Teste", password_hash="x",
             created_at=datetime(2026, 12, 19, 23, 58),
             concurso_json=json.dumps(concurso) if concurso else "")
    db.add(u); db.commit(); db.refresh(u); return u


def teste_preset_padrao():
    with SessionLocal() as db:
        nova = _user(db, "nova@teste.local")
        inss = _user(db, "inss@teste.local", {"nome": "INSS", "materias": []})
        dpe = _user(db, "dpe@teste.local", {"nome": "DPE-PB", "preset": "dpe-pb"})
        assert cockpit.preset_efetivo(db, f"user:{nova.id}") == "dpe-pb"
        assert cockpit.preset_efetivo(db, f"user:{inss.id}") == ""
        assert cockpit.preset_efetivo(db, f"user:{dpe.id}") == "dpe-pb"
        assert cockpit.preset_efetivo(db, "visitante") == ""
        assert cockpit.preset_efetivo(db, f"user:{nova.id}", "dpe-pb") == "dpe-pb"


if __name__ == "__main__":
    teste_preset_padrao()
    print("test_v1717f_preset: OK")
