import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question
from app.services import revisao

def nova_db(created_sql):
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
    db.execute(text(
        "INSERT INTO attempts (owner_id, client_id, question_id, "
        "selected_option, is_correct, elapsed_seconds, timed_out, "
        "created_at) VALUES ('user:1', NULL, :q, 'A', 1, 10, 0, "
        "'2026-12-31 15:00:00')"), {"q": q.id})
    # created_at legado ilegivel/BLOB na QUESTAO (padrao S-744).
    db.execute(text(f"UPDATE questions SET created_at={created_sql}"))
    db.commit(); db.expunge_all()
    return db

def test_estatisticas_nao_500_com_created_at_legado_da_questao():
    # S-793 saneou o created_at da TENTATIVA via CAST, mas a
    # estatistica carregava a Question inteira: uma linha legada
    # com created_at ilegivel derrubava estatisticas_assuntos
    # (500) mesmo com a tentativa valida contando.
    for created_sql in ("'lixo'", "CAST('lixo' AS BLOB)"):
        db = nova_db(created_sql)
        r = revisao.estatisticas_assuntos(db, "user:1")
        assert r["attempts"] == 1 and r["correct"] == 1, r
        assert r["by_subject"][0]["last_at"].startswith(
            "2026-12-31T15:00"), r
