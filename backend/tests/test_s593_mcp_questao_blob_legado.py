"""S-593: questao legada fora de tipo derrubava a ferramenta MCP:
_questao_out/_gabarito_respondivel saiam crus (subject/topic/
statement BLOB, year em texto lixo) e o BLOB estourava o JSON da
resposta; com filtro de disciplina o _sem_acento ainda recebia
bytes (TypeError). S-582 normalizou a disciplina do progresso —
a questao da ferramenta ficou (classe S-510/S-544).

Nao-texto vale vazio/None so naquele campo, year em texto
numerico vale como numero, sem apagar a questao do acervo.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s593-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import Attempt, Base, Question, User  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    u = User(email="s593@e.com", name="S593", password_hash="x")
    db.add(u)
    db.flush()
    dono = f"user:{u.id}"
    suja = Question(owner_id=dono, subject="Administrativo", topic="T",
                    statement="Questao suja?", correct_option="A",
                    option_a="a", option_b="b", answer_verified=True,
                    needs_review=False, arquivada=False)
    boa = Question(owner_id=dono, subject="Administrativo", topic="T",
                   statement="Questao boa?", correct_option="B",
                   option_a="a", option_b="b", answer_verified=True,
                   needs_review=False, arquivada=False, year=2024)
    db.add_all([suja, boa])
    db.flush()
    db.add(Attempt(owner_id=dono, question_id=suja.id,
                   selected_option="B", is_correct=False))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET subject = X'4142', topic = X'43',"
            " exam_board = X'44', year = 'lixo', orgao = X'45',"
            " explanation = X'46' WHERE id = :q"), {"q": suja.id})
        conn.execute(text(
            "UPDATE attempts SET selected_option = X'42'"
            " WHERE question_id = :q"), {"q": suja.id})
    db.expire_all()
    return db, u


def test_questoes_buscar_blob_degrada_so_o_campo():
    db, u = _db()
    out = mcp_connector._ferramenta_questoes(
        db, u, {"disciplina": "administrativo",
                "incluir_gabarito": True})
    json.dumps(out, allow_nan=False)
    por_enunciado = {q["enunciado"]: q for q in out["questoes"]}
    # a boa casa o filtro e segue intacta, com gabarito verificado
    boa = por_enunciado["Questao boa?"]
    assert boa["disciplina"] == "Administrativo" and boa["ano"] == 2024
    assert boa["gabarito"] == "B", boa
    # a suja nao derruba a ferramenta nem sai crua
    suja = [q for q in out["questoes"]
            if q["enunciado"] == "Questao suja?"]
    if suja:
        assert suja[0]["disciplina"] == "" and suja[0]["ano"] is None
        assert suja[0]["comentario"] is None, suja


def test_erros_recentes_blob_nao_derruba():
    db, u = _db()
    out = mcp_connector._ferramenta_erros(db, u, {})
    json.dumps(out, allow_nan=False)
    assert len(out["erros"]) == 1, out
    assert out["erros"][0]["respondeu"] is None, out
    assert out["erros"][0]["disciplina"] == "", out


if __name__ == "__main__":
    test_questoes_buscar_blob_degrada_so_o_campo()
    test_erros_recentes_blob_nao_derruba()
    print("S-593 OK")
