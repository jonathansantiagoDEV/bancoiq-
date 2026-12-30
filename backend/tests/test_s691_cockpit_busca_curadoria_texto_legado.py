"""S-691: needs_review/arquivada legadas em texto ("true"/"sim")
nao casavam o isnot(True) da busca global nem do indice
pre-carregado (cockpit): enunciado de questao em Curadoria/
arquivada aparecia na busca e no indice local, embora lista/
sessao/pacote ja a excluam (S-641/S-681). A digital do indice
(is_(True)) idem nao via a flag em texto. "false" segue achavel.

Filtro pelo CAST p/ texto: so afirmativa explicita exclui.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s691-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

DONO = "user:691"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Zumbido691 questao boa?",
                      "Zumbido691 questao curadoria?",
                      "Zumbido691 questao arquivada?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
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


def test_busca_e_indice_sem_curadoria_arquivada_texto():
    db, ids = _db()
    achadas = cockpit.busca(db, DONO, "zumbido691")["questoes"]
    assert [q["id"] for q in achadas] == [ids[0]], achadas
    cockpit._INDICE_CACHE.clear()
    indice = cockpit.indice_busca(db, DONO)["questoes"]
    assert [q["id"] for q in indice] == [ids[0]], indice


if __name__ == "__main__":
    test_busca_e_indice_sem_curadoria_arquivada_texto()
    print("S-691 OK")
