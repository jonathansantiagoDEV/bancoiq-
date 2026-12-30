"""S-726: arquivada legada em texto ("true"/"sim") nao casava o
isnot(True) cru dos caminhos de importacao do main: a arquivada
recebia gabarito do arquivo separado (link/pendente), contava
como existente no reenvio duplicado e era APAGADA no "apagar sem
gabarito" (arquivada e historico preservado, P0.3). S-644 saneou
as contagens de /imports e do catalogo — os isnot(True) da
importacao ficaram.

Flag afirmativa explicita (true/1/sim pelo CAST, padrao S-641)
exclui; negativa em texto segue ativa, sem apagar questao.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s726-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question, SourceFile  # noqa: E402

DONO = "user:726"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    arq = SourceFile(owner_id=DONO, original_name="prova-s726.txt",
                     stored_path="x", mime_type="text/plain",
                     sha256="s726", extracted_text="questoes")
    gab = SourceFile(owner_id=DONO,
                     original_name="prova-s726_gabarito.txt",
                     stored_path="y", mime_type="text/plain",
                     sha256="s726g",
                     extracted_text="GABARITO\n1. B\n2. C\n3. D\n")
    db.add_all([arq, gab])
    db.flush()
    ids = []
    for numero, enunciado in ((1, "Arquivada em texto?"),
                              (2, "Ativa sem gabarito?"),
                              (3, "Negativa em texto com gabarito?")):
        q = Question(owner_id=DONO, source_file_id=arq.id,
                     source_question_number=str(numero),
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A" if numero == 3 else None,
                     answer_verified=False, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='false'"
                          " WHERE id=:i"), {"i": ids[2]})
    db.expire_all()
    return db, arq, gab, ids


def test_gabarito_separado_nao_toca_arquivada_texto():
    db, arq, gab, ids = _db()
    r = main.link_answer_file(db, gab, permitir_ia=False)
    db.expire_all()
    assert db.get(Question, ids[0]).correct_option is None
    assert db.get(Question, ids[1]).correct_option == "C"
    assert "aplicado em 1" in r["message"], r


def test_apagar_sem_gabarito_preserva_arquivada_texto():
    db, arq, _gab, ids = _db()
    r = main.delete_unanswered(arq.id, request=None, aluno=DONO, db=db)
    db.expire_all()
    assert db.get(Question, ids[0]) is not None  # arquivada fica
    assert db.get(Question, ids[1]) is None      # ativa sem gabarito sai
    assert db.get(Question, ids[2]) is not None
    assert r["deleted_questions"] == 1, r


if __name__ == "__main__":
    test_gabarito_separado_nao_toca_arquivada_texto()
    test_apagar_sem_gabarito_preserva_arquivada_texto()
    print("S-726 OK")
