"""S-544: questao legada nao-texto (statement/subject BLOB de
coluna antiga sem tipo forte) derrubava a fila de revisao inteira:
corrigir_disciplina/norm recebiam bytes crus (TypeError no
normalize) e _respondivel fazia .strip() cru. S-510/S-522 cobriram
o pacote offline e o simulado — a revisao ficou.

Nao-texto vale vazio: questao sem enunciado de texto e invalida
(excluida, contada), subject sujo com enunciado/gabarito bons entra
como A classificar, apoio sujo degrada so ele. Questao boa igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s544-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Enunciado sujo?", "Enunciado bom?"):
        q = Question(owner_id="user:544",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A", answer_verified=True,
                     fonte="oficial_fcc", year=2024)
        db.add(q)
        db.commit()
        db.add(RevisaoEspacada(
            owner_id="user:544", question_id=q.id, etapa=0,
            vencimento=AGORA - timedelta(days=1),
            acertos_seguidos=0, erros=1, concluida=False))
        db.commit()
        ids.append(q.id)
    with engine.begin() as conn:
        # suja: enunciado BLOB (sem texto resolvivel)
        conn.execute(text(
            "UPDATE questions SET statement = X'456E756E636961646F'"
            " WHERE id = :q"), {"q": ids[0]})
        # boa com apoio sujo: subject/fonte BLOB, year texto numerico
        conn.execute(text(
            "UPDATE questions SET subject = X'4142',"
            " fonte = X'4142', year = '2024' WHERE id = :q"),
            {"q": ids[1]})
    db.expire_all()
    return db, ids


def test_fila_questao_nao_texto_degrada_so_ela():
    db, (suja, boa) = _db()
    fila = revisao.fila(db, "user:544", AGORA)
    json.dumps(fila, allow_nan=False)
    assert fila["excluidas_invalidas"] == 1, fila
    assert [q["id"] for q in fila["questoes"]] == [boa], fila
    item = fila["questoes"][0]
    assert item["subject"] == "A classificar", item
    assert item["statement"] == "Enunciado bom?", item
    assert item["fonte"] == "", item
    assert item["year"] == 2024, item


def test_respondivel_e_estatisticas_nao_texto():
    assert revisao._respondivel(Question(
        statement=b"Enunciado?", correct_option="A",
        option_a="A")) is False
    assert revisao._respondivel(Question(
        statement="Enunciado?", correct_option=b"A",
        option_a="A")) is False
    assert revisao._respondivel(Question(
        statement="Enunciado?", correct_option="A",
        option_a=b"A")) is False
    assert revisao._respondivel(Question(
        statement="Enunciado?", correct_option="a",
        option_a="A")) is True
    db, _ids = _db()
    stats = revisao.estatisticas_assuntos(db, "user:544")
    json.dumps(stats, allow_nan=False)


if __name__ == "__main__":
    test_fila_questao_nao_texto_degrada_so_ela()
    test_respondivel_e_estatisticas_nao_texto()
    print("S-544 OK")
