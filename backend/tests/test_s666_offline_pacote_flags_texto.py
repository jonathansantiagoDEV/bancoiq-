"""S-666: needs_review/arquivada legados em texto no pacote
offline (montar_pacote): 'true'/'sim' nao casavam o isnot(True)
e questao em curadoria/arquivada descia para o aparelho com
gabarito, para resolver offline como se estivesse pronta.
S-654 saneou o registrar_resposta; o pacote ficou.

So afirmativa explicita (true/1/sim pelo CAST) exclui;
negativa em texto segue no pacote, sem apagar questao.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s666-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import offline  # noqa: E402

DONO = "user:666"


def test_pacote_fora_curadoria_arquivada_texto():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Em curadoria?", "Arquivada?", "Boa?",
                      "Boa negativa?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False, nivel="medio")
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada=' sim '"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='0' WHERE id=:i"), {"i": ids[2]})
        conn.execute(text("UPDATE questions SET needs_review='nao',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[3]})
    db.expire_all()
    pacote = offline.montar_pacote(db, DONO)
    assert [q["id"] for q in pacote["questoes"]] == ids[2:], pacote
    assert pacote["total"] == 2, pacote


if __name__ == "__main__":
    test_pacote_fora_curadoria_arquivada_texto()
    print("S-666 OK")
