"""S-466: MCP progresso_resumo contava tentativa sem gabarito
(is_correct=None) como resposta no denominador.

Tentativa de questao sem gabarito grava is_correct=None (nem acerto
nem erro, classe S-183); site/cockpit/revisao excluem do total
(isnot(None)), mas o MCP contava todas: respostas infladas e
acerto_pct derrubado para a IA do aluno.
"""
import os, sys, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s466-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import Attempt, Base, Question


def test_sem_gabarito_fora_do_denominador():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(owner_id="user:466", subject="Direito Constitucional",
                 topic="Direitos", correct_option="A", option_a="a",
                 option_b="b", statement="Questao s466?")
    db.add(q); db.flush()
    db.add(Attempt(owner_id="user:466", question_id=q.id, is_correct=True))
    db.add(Attempt(owner_id="user:466", question_id=q.id, is_correct=False))
    db.add(Attempt(owner_id="user:466", question_id=q.id, is_correct=None))
    db.commit()
    out = mcp_connector._ferramenta_progresso(
        db, types.SimpleNamespace(id=466, concurso_json=""), {})
    assert out["respostas"] == 2, out
    assert out["acertos"] == 1, out
    assert out["acerto_pct"] == 50, out
    assert sum(d["respostas"] for d in out["por_disciplina"]) == 2, out


if __name__ == "__main__":
    test_sem_gabarito_fora_do_denominador()
    print("S-466 OK")
