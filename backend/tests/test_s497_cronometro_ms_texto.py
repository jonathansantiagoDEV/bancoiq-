"""S-497: cronometro atualizado_em_ms gravado como texto legado
(coluna antiga sem tipo forte) derrubava o GET /cronometro com
ValueError no int(row.atualizado_em_ms or 0) cru (500), enquanto o
/estado ja usava o _quando_sync tolerante.

Leitura degrada so o carimbo sujo (0); texto numerico legitimo
segue valendo como numero.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s497-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    # tabela legada: atualizado_em_ms como TEXT (sem afinidade de
    # inteiro), como linha antiga/migrada pode ter ficado
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE cronometro_estado"))
        conn.execute(text(
            "CREATE TABLE cronometro_estado (id INTEGER PRIMARY KEY,"
            " owner_id VARCHAR(120), estado_json TEXT,"
            " atualizado_em_ms TEXT)"))
        conn.execute(text(
            "INSERT INTO cronometro_estado (owner_id, estado_json,"
            " atualizado_em_ms) VALUES ('user:7', '{\"v\": 1}', 'lixo')"))
        conn.execute(text(
            "INSERT INTO cronometro_estado (owner_id, estado_json,"
            " atualizado_em_ms) VALUES ('user:8', '{\"v\": 1}', '123456')"))
    return sessionmaker(bind=engine, autoflush=False,
                        expire_on_commit=False)()


def test_cronometro_ms_texto_nao_derruba_leitura():
    db = _db()
    out = main.cronometro_ler(user=SimpleNamespace(id=7), db=db)
    assert out == {"estado": {"v": 1}, "atualizadoEm": 0}, out
    bom = main.cronometro_ler(user=SimpleNamespace(id=8), db=db)
    assert bom["atualizadoEm"] == 123456, bom


if __name__ == "__main__":
    test_cronometro_ms_texto_nao_derruba_leitura()
    print("S-497 OK")
