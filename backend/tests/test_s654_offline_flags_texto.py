"""S-654: flags legadas em texto na resposta offline/online
(registrar_resposta): needs_review='false' e truthy no Python e
a questao boa era recusada como "fora do acervo";
answer_verified='false' tambem e truthy e gabarito NAO
verificado pontuava e era revelado como conferido. S-631
saneou montar simulado e S-641 a lista/sessao; o registrar
do offline ficou lendo o bool cru do ORM.

So afirmativa explicita (true/1/sim pelo CAST p/ texto) liga
curadoria/arquivada/verificada; negativa em texto segue como
o False gravado, sem inventar gabarito.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s654-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import offline  # noqa: E402

DONO = "user:654"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Boa nao verificada?", "Em curadoria?",
                      "Boa verificada?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=False, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='false',"
            " arquivada='false', answer_verified='false'"
            " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE questions SET needs_review='true',"
            " arquivada='false', answer_verified='true'"
            " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text(
            "UPDATE questions SET needs_review='false',"
            " arquivada='false', answer_verified=' sim '"
            " WHERE id=:i"), {"i": ids[2]})
    db.expire_all()
    return db, ids


def _responder(db, qid, client_id):
    return offline.registrar_resposta(db, DONO, {
        "client_id": client_id, "question_id": qid,
        "selected_option": "A"})


def test_boa_nao_verificada_texto_nao_pontua_nem_revela():
    db, ids = _db()
    r = _responder(db, ids[0], "s654-cliente-1")
    assert r["status"] == "sincronizada", r
    assert r["is_correct"] is None, r
    assert r["answer_verified"] is False, r
    assert r["correct_option"] is None, r
    db.commit()
    # retry (duplicada) tambem nao revela gabarito nao verificado
    r2 = _responder(db, ids[0], "s654-cliente-1")
    assert r2["status"] == "duplicada", r2
    assert r2["answer_verified"] is False, r2
    assert r2["correct_option"] is None, r2


def test_curadoria_texto_recusa_e_verificada_texto_pontua():
    db, ids = _db()
    r = _responder(db, ids[1], "s654-cliente-2")
    assert r["status"] == "recusada", r
    r = _responder(db, ids[2], "s654-cliente-3")
    assert r["status"] == "sincronizada", r
    assert r["is_correct"] is True, r
    assert r["answer_verified"] is True, r
    assert r["correct_option"] == "A", r


if __name__ == "__main__":
    test_boa_nao_verificada_texto_nao_pontua_nem_revela()
    test_curadoria_texto_recusa_e_verificada_texto_pontua()
    print("S-654 OK")
