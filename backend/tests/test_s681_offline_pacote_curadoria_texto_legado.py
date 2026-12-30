"""S-681: needs_review/arquivada legadas em texto ("true" de
coluna antiga) nao casavam o isnot(True) do montar_pacote:
questao em Curadoria/arquivada entrava no pacote offline COM
gabarito, embora registrar_resposta a recuse (S-654 saneou o
registro; o pacote ficou). "false" em texto segue no pacote.

Filtro pelo CAST p/ texto: so afirmativa explicita exclui;
negativa/NULL/lixo segue como o isnot(True) de hoje.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s680-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import offline  # noqa: E402

DONO = "user:680"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao boa pacote?", "Questao curadoria pacote?",
                      "Questao arquivada pacote?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", nivel="medio", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='false', arquivada='false'"
            " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE questions SET needs_review=' true ' WHERE id=:i"),
            {"i": ids[1]})
        conn.execute(text(
            "UPDATE questions SET arquivada='sim' WHERE id=:i"),
            {"i": ids[2]})
    db.expire_all()
    return db, ids


def test_pacote_sem_curadoria_arquivada_texto():
    db, ids = _db()
    pacote = offline.montar_pacote(db, DONO)
    no_pacote = [q["id"] for q in pacote["questoes"]]
    assert no_pacote == [ids[0]], pacote
    assert pacote["total"] == 1, pacote


if __name__ == "__main__":
    test_pacote_sem_curadoria_arquivada_texto()
    print("S-681 OK")
