"""S-336: MCP progresso_resumo contava no total tentativa cuja
questao nao existe mais, mas por_disciplina (join) nao — denominador
e soma das disciplinas divergiam."""
import os, sys, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s336-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import Attempt, Base, Question

def test_total_igual_soma_disciplinas():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(owner_id="user:336", subject="Direito Constitucional",
                 topic="Direitos", correct_option="A", option_a="a",
                 option_b="b", statement="Questao s336?")
    db.add(q); db.flush()
    db.add(Attempt(owner_id="user:336", question_id=q.id, is_correct=True))
    db.commit()
    # tentativa orfa (questao apagada) via SQL sem FK
    db.execute(text("PRAGMA foreign_keys=OFF"))
    db.execute(text("INSERT INTO attempts (owner_id, question_id, is_correct,"
                    " elapsed_seconds, timed_out, created_at) VALUES"
                    " ('user:336', 999999, 0, 0, 0, '2026-12-27 10:00:00')"))
    db.commit()
    out = mcp_connector._ferramenta_progresso(
        db, types.SimpleNamespace(id=336, concurso_json=""), {})
    assert out["respostas"] == 1, out
    assert out["acerto_pct"] == 100, out
    assert sum(d["respostas"] for d in out["por_disciplina"]) == out["respostas"], out
