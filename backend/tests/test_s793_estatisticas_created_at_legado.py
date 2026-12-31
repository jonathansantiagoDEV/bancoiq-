import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question
from app.services import revisao

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[Question.__table__,
                                          Attempt.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q)
    return db, q

def tentativa_legada(db, qid, ok, created_at_sql):
    db.execute(text(
        "INSERT INTO attempts (owner_id, question_id, selected_option, "
        "is_correct, elapsed_seconds, timed_out, created_at) VALUES "
        f"('user:1', :q, 'A', :ok, 10, 0, {created_at_sql})"),
        {"q": qid, "ok": ok})
    db.commit(); db.expunge_all()

def test_created_at_ilegivel_nao_derruba_estatisticas():
    # S-768 pos CAST no created_at da fila/backfill, mas
    # estatisticas_assuntos ainda lia Attempt.created_at cru: uma
    # tentativa legada com data em texto ilegivel estourava no
    # processor DateTime do ORM e a tela de estatisticas inteira
    # respondia 500 para sempre. A tentativa conta (acerto provavel
    # pelo is_correct); so o last_at dela fica sem data.
    db, q = nova_db(); qid = q.id
    tentativa_legada(db, qid, 1, "'lixo'")
    tentativa_legada(db, qid, 0, "CAST('2026-12-30 10:00:00' AS BLOB)")
    stats = revisao.estatisticas_assuntos(db, "user:1")
    assert stats["attempts"] == 2, stats
    assert stats["correct"] == 1, stats
    # Data legada parseavel (mesmo em BLOB) vale como last_at.
    assert stats["by_subject"][0]["last_at"].startswith("2026-12-30"), stats
