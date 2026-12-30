"""S-728: revalidar do saneamento pulava questao com
arquivada="false" em texto (bool("false") no ORM): gabarito
marcado na Curadoria / aplicado do arquivo separado nao
recalculava needs_review e a questao boa seguia presa na
Curadoria com motivo velho. S-716 saneou as flags de sanear e
da fusao — o `if getattr(q, "arquivada")` do revalidar ficou.

Leitura pelo CAST p/ texto (padrao S-716): so afirmativo
explicito pula a revalidacao (arquivada nao volta, P0.3);
negativa em texto revalida normal.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Question
from app.services import saneamento


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado, gabarito, problema in (
            ("Questao boa com gabarito marcado na curadoria?",
             "B", True),
            ("Questao arquivada sem gabarito nenhum gravado?",
             None, False)):
        q = Question(owner_id="user:728",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="alternativa um",
                     option_b="alternativa dois",
                     option_c="alternativa tres",
                     option_d="alternativa quatro",
                     option_e="alternativa cinco",
                     correct_option=gabarito, answer_verified=True,
                     needs_review=problema,
                     review_reasons="motivo velho" if problema else "",
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET arquivada='false'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": ids[1]})
    db.expire_all()
    return db, ids


def test_revalidar_negativa_texto_recalcula():
    db, ids = _db()
    q = db.get(Question, ids[0])
    saneamento.revalidar([q])
    assert q.needs_review is False, q.review_reasons
    assert "motivo velho" not in q.review_reasons, q.review_reasons


def test_revalidar_arquivada_texto_nao_volta():
    db, ids = _db()
    q = db.get(Question, ids[1])
    saneamento.revalidar([q])
    # arquivada de verdade: revalidacao nao mexe (P0.3)
    assert q.needs_review is False
    assert q.review_reasons == ""


if __name__ == "__main__":
    test_revalidar_negativa_texto_recalcula()
    test_revalidar_arquivada_texto_nao_volta()
    print("S-728 OK")
