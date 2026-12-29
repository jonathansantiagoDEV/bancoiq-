"""S-487: linha legada de source_files com NULL em
original_name/status/created_at (coluna antiga sem NOT NULL)
derrubava GET /imports inteiro com AttributeError (500):
f.status.value e f.created_at.isoformat() sem guarda, e
original_name None recusava no SourceOut.

Degrada so o campo sujo (vazio), sem esconder o arquivo nem
derrubar a lista; arquivo normal segue igual.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s487-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base  # noqa: E402


class _Req:
    headers = {}
    client = SimpleNamespace(host="127.0.0.1")


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    # tabela legada anulavel (como a de producao, criada antes dos
    # defaults do modelo)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE source_files"))
        conn.execute(text(
            "CREATE TABLE source_files (id INTEGER PRIMARY KEY,"
            " owner_id VARCHAR(120), original_name VARCHAR(255),"
            " stored_path VARCHAR(500), mime_type VARCHAR(120),"
            " sha256 VARCHAR(64), extracted_text TEXT, banca VARCHAR(80),"
            " ano INTEGER, orgao VARCHAR(160), cargo VARCHAR(160),"
            " nivel VARCHAR(20), fonte VARCHAR(30),"
            " prova_oficial BOOLEAN, status VARCHAR(20),"
            " created_at DATETIME)"))
        conn.execute(text(
            "INSERT INTO source_files (owner_id, original_name,"
            " extracted_text, status, created_at)"
            " VALUES ('aluno:x', NULL, 'abc', NULL, NULL)"))
        conn.execute(text(
            "INSERT INTO source_files (owner_id, original_name,"
            " extracted_text, status, created_at) VALUES"
            " ('aluno:x', 'prova.pdf', 'abcd', 'completed',"
            " '2026-12-01 10:00:00')"))
        conn.execute(text(
            "INSERT INTO source_files (owner_id, original_name,"
            " extracted_text, status, created_at) VALUES"
            " ('aluno:x', 'velho.pdf', 'ab', 'lixo', NULL)"))
    return sessionmaker(bind=engine, autoflush=False,
                        expire_on_commit=False)()


def test_imports_null_legado_nao_derruba_lista():
    out = main.list_imports(_Req(), aluno="aluno:x", db=_db())
    assert len(out) == 3, out
    por_nome = {o.original_name: o for o in out}
    sujo = por_nome[""]
    assert sujo.status == "", sujo
    assert sujo.created_at == "", sujo
    assert sujo.extracted_characters == 3, sujo
    bom = por_nome["prova.pdf"]
    assert bom.status == "completed", bom
    assert bom.created_at.startswith("2026-12-01"), bom
    # status fora do enum (legado) degrada p/ vazio, nao LookupError
    assert por_nome["velho.pdf"].status == "", por_nome["velho.pdf"]


if __name__ == "__main__":
    test_imports_null_legado_nao_derruba_lista()
    print("S-487 OK")
