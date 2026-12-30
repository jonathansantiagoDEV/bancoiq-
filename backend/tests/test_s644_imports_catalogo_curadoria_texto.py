"""S-644: contagens de /imports e do catalogo de provas com
flag legada em texto: needs_review='true' nao casava o
is_(True) dos problemas nem saia do isnot(True) das prontas
(curadoria contava como pronta e sumia dos problemas),
arquivada='true' contava pronta/sem gabarito e a prova ja
importada inflava no selo "ja no acervo". S-616 saneou os
campos do SourceOut e S-190 o sem-gabarito — as flags das
contagens ficaram.

Flag afirmativa explicita (true/1/sim pelo CAST) decide;
negativa em texto segue contando, sem apagar questao.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s644-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question, SourceFile  # noqa: E402

DONO = "user:644"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    arq = SourceFile(owner_id=DONO, original_name="prova-s644.txt",
                     stored_path="x", mime_type="text/plain",
                     sha256="s644")
    db.add(arq)
    db.flush()
    ids = []
    for enunciado, gabarito in (("Em curadoria?", "A"),
                                ("Arquivada sem gabarito?", None),
                                ("Boa?", "B")):
        q = Question(owner_id=DONO, source_file_id=arq.id,
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option=gabarito, answer_verified=True,
                     needs_review=False, arquivada=False,
                     fonte="oficial_fcc", orgao="DPE-PB",
                     cargo="Tecnico", year=2026)
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='sim'"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[2]})
    db.expire_all()
    return db, arq.id


def test_imports_contagens_flag_texto():
    db, arq_id = _db()
    linhas = main.list_imports(request=None, aluno=DONO, db=db)
    linha = [f for f in linhas if f.id == arq_id][0]
    assert linha.questions == 1, linha
    assert linha.with_problems == 1, linha
    assert linha.without_answer == 0, linha


def test_catalogo_no_acervo_flag_texto():
    db, _arq_id = _db()
    prova = {"arquivo_preparado": "prova-s644.txt", "orgao": "DPE-PB",
             "cargo": "Tecnico", "ano": 2026}
    assert main._prova_no_acervo(db, prova, DONO) == 1


if __name__ == "__main__":
    test_imports_contagens_flag_texto()
    test_catalogo_no_acervo_flag_texto()
    print("S-644 OK")
