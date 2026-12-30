"""S-715: needs_review/arquivada legados em texto ("true"/
" sim ") nao casavam o isnot(True) cru das facetas
(metadados.facetas/_contagens): questao em Curadoria/arquivada
entrava no total, nos ids do filtro (a tela monta a sessao a
partir deles) e em todas as contagens por dimensao, embora
lista/sessao/stats ja a excluam (S-641/S-642). A digital do
cache das facetas tambem lia a flag pelo CAST p/ inteiro
('true'/'false' viram 0 no SQLite): virar a flag em texto nao
mudava a digital e o cache servia a contagem velha por 60 s.

Flag afirmativa explicita pelo CAST p/ texto exclui (padrao
S-641); negativa/lixo segue contando, sem esconder a boa.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s715-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import metadados  # noqa: E402

DONO = "user:715"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao boa s715?", "Questao curadoria s715?",
                      "Questao arquivada s715?"):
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
            "UPDATE questions SET needs_review='false',"
            " arquivada='false' WHERE id=:i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE questions SET needs_review='true' WHERE id=:i"),
            {"i": ids[1]})
        conn.execute(text(
            "UPDATE questions SET arquivada=' sim ' WHERE id=:i"),
            {"i": ids[2]})
    db.expire_all()
    return db, engine, ids


def test_facetas_fora_curadoria_arquivada_texto():
    db, _engine, ids = _db()
    r = metadados.facetas(db, DONO, {})
    assert r["total"] == 1, r
    assert r["ids"] == [ids[0]], r
    assert r["disciplinas"] == [
        {"valor": "Direito Constitucional", "questoes": 1}], r
    assert r["assuntos_total"] == 1, r


def test_digital_muda_quando_flag_texto_vira():
    db, engine, ids = _db()
    antes = main._digital_facetas(db, (DONO,))
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='true' WHERE id=:i"),
            {"i": ids[0]})
    db.expire_all()
    depois = main._digital_facetas(db, (DONO,))
    assert depois != antes, (antes, depois)


if __name__ == "__main__":
    test_facetas_fora_curadoria_arquivada_texto()
    test_digital_muda_quando_flag_texto_vira()
    print("S-715 OK")
