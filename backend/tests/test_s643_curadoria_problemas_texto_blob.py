"""S-643: GET /acervo/problemas (Curadoria) com flag legada
em texto: needs_review='true' nao casava o is_(True) e a
questao em curadoria sumia da fila que a corrigiria;
arquivada='true' nao casava o isnot(True) e a arquivada
ressuscitava na fila. E linha em curadoria com BLOB em
enunciado/gabarito/disciplina derrubava a lista inteira no
.strip() cru e no JSON (classe S-630, que cobriu a lista de
questoes e nao a curadoria).

Flag afirmativa explicita (true/1/sim pelo CAST) decide a
fila; nao-texto degrada so o campo p/ vazio, sem gabarito
inventado e sem apagar a linha.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s643-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question, SourceFile  # noqa: E402

DONO = "user:643"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    arq = SourceFile(owner_id=DONO, original_name="prova.txt",
                     stored_path="x", mime_type="text/plain",
                     sha256="s643")
    db.add(arq)
    db.flush()
    ids = []
    for enunciado in ("Em curadoria texto?", "Arquivada texto?",
                      "Boa texto?", "Suja blob?"):
        q = Question(owner_id=DONO, source_file_id=arq.id,
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A", answer_verified=False,
                     needs_review=True, arquivada=False,
                     review_reasons="teste")
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false'"
                          " WHERE id=:i"), {"i": ids[2]})
        conn.execute(text(
            "UPDATE questions SET statement=X'FFFE', subject=X'FF',"
            " correct_option=X'FF', review_reasons=X'FF',"
            " explanation=X'FF', source_question_number=X'FF'"
            " WHERE id=:i"), {"i": ids[3]})
        conn.execute(text("UPDATE source_files SET"
                          " original_name=X'FF' WHERE id=:i"),
                     {"i": arq.id})
    db.expire_all()
    return db, ids


def test_curadoria_flag_texto_e_blob_nao_derruba():
    db, ids = _db()
    linhas = main.acervo_problemas(request=None, aluno=DONO, db=db)
    json.dumps(linhas, allow_nan=False)
    por_id = {linha["id"]: linha for linha in linhas}
    assert sorted(por_id) == sorted([ids[0], ids[3]]), linhas
    assert por_id[ids[0]]["gabarito"] == "A", por_id[ids[0]]
    suja = por_id[ids[3]]
    assert suja["enunciado"] == "" and suja["disciplina"] == "", suja
    assert suja["gabarito"] is None and suja["sem_gabarito"] is True, suja
    assert suja["arquivo"] == "" and suja["numero"] is None, suja


if __name__ == "__main__":
    test_curadoria_flag_texto_e_blob_nao_derruba()
    print("S-643 OK")
