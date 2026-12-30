"""S-727: _contagens da classificacao lia needs_review/arquivada
crus do ORM: flag legada em texto ("false") vira True no bool()
e a questao boa sumia do total/a_classificar contando como
arquivada excluida (nunca classificada, relatorio mentindo);
"true" em texto tambem lia True, mas pelo motivo errado a
negativa era tratada igual a afirmativa. S-402 saneou a
disciplina efetiva das contagens — as flags ficaram.

Leitura pelo CAST p/ texto (padrao S-641/S-716): so afirmativo
explicito exclui; negativa em texto segue no total.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Question
from app.services import classificacao


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao boa sem topico do cidadao brasileiro?",
                      "Questao arquivada em texto do cidadao?",
                      "Questao em curadoria em texto do cidadao?"):
        q = Question(owner_id="local-dev",
                     subject="Direito Constitucional", topic="",
                     statement=enunciado, option_a="a", option_b="b",
                     option_c="c", option_d="d", option_e="e",
                     correct_option="A", answer_verified=True,
                     needs_review=False, arquivada=False,
                     nivel="medio")
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='sim',"
                          " arquivada='nao' WHERE id=:i"),
                     {"i": ids[2]})
    db.expire_all()
    return db, ids


def test_contagens_flags_texto():
    db, ids = _db()
    c = classificacao._contagens(db, ["local-dev"])
    assert c["total"] == 1, c
    assert c["a_classificar"] == 1, c
    assert c["_a_classificar_ids"] == [ids[0]], c
    assert c["excluidas_arquivadas"] == 1, c
    assert c["excluidas_needs_review"] == 1, c


if __name__ == "__main__":
    test_contagens_flags_texto()
    print("S-727 OK")
