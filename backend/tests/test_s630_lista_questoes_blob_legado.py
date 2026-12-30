"""S-630: questao legada com BLOB/nao-texto derrubava GET
/questions e /questions/sessao ANTES do QuestionOut: o
pre-processamento do main (descontaminar_enunciado/
limpar_alternativa/corrigir_disciplina e o .strip() cru do
gabarito/alternativas) estoura TypeError/AttributeError com
bytes/int. O S-592 degradou o campo sujo no schema — a lista
inteira seguia caindo por uma linha, sem nem chegar nele.

Nao-texto degrada so o campo (vazio) na leitura, igual ao
S-592: questao suja continua na lista sem gabarito inventado,
boa segue intacta e a sessao so traz a respondivel.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s630-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.schemas import QuestionOut  # noqa: E402

DONO = "user:630"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    suja = Question(owner_id=DONO, subject="Direito Constitucional",
                    topic="Art. 5", statement="Enunciado sujo?",
                    option_a="A", option_b="B", option_c="C",
                    option_d="D", option_e="E", correct_option="A",
                    answer_verified=True, needs_review=False,
                    arquivada=False)
    boa = Question(owner_id=DONO, subject="Direito Constitucional",
                   topic="Art. 5", statement="Enunciado bom?",
                   option_a="A", option_b="B", option_c="C",
                   option_d="D", option_e="E", correct_option="B",
                   answer_verified=True, needs_review=False,
                   arquivada=False)
    db.add_all([suja, boa])
    db.commit()
    suja_id, boa_id = suja.id, boa.id
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET statement=X'FFFE', subject=X'FF',"
            " topic=X'FF', option_a=X'FF', correct_option=X'FF'"
            " WHERE id=:i"), {"i": suja_id})
    db.expire_all()
    return db, suja_id, boa_id


def test_lista_questoes_blob_nao_derruba():
    db, suja_id, boa_id = _db()
    linhas = main.list_questions(None, filtros={}, preset="",
                                 aluno=DONO, db=db)
    saidas = [QuestionOut.model_validate(x) for x in linhas]
    json.dumps([x.model_dump() for x in saidas], allow_nan=False)
    por_id = {x.id: x for x in saidas}
    assert por_id[suja_id].statement == "", por_id[suja_id]
    assert por_id[suja_id].option_a == "", por_id[suja_id]
    assert por_id[suja_id].correct_option is None, por_id[suja_id]
    assert por_id[boa_id].statement == "Enunciado bom?"
    assert por_id[boa_id].correct_option == "B"


def test_sessao_questoes_blob_nao_derruba():
    # sessao resolve o dono pelo ?aluno= do aparelho: banco proprio
    # com dono visitante, mesma linha suja.
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db2 = sessionmaker(bind=engine, autoflush=False,
                       expire_on_commit=False)()
    dono = "aluno:aparelho-s630"
    suja = Question(owner_id=dono, subject="Direito Constitucional",
                    topic="Art. 5", statement="Suja?", option_a="A",
                    option_b="B", option_c="C", option_d="D",
                    option_e="E", correct_option="A",
                    answer_verified=True, needs_review=False,
                    arquivada=False)
    boa = Question(owner_id=dono, subject="Direito Constitucional",
                   topic="Art. 5", statement="Boa?", option_a="A",
                   option_b="B", option_c="C", option_d="D",
                   option_e="E", correct_option="B",
                   answer_verified=True, needs_review=False,
                   arquivada=False)
    db2.add_all([suja, boa])
    db2.commit()
    boa2_id = boa.id
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET statement=X'FFFE', option_a=X'FF',"
            " correct_option=X'FF' WHERE id=:i"), {"i": suja.id})
    db2.expire_all()
    from types import SimpleNamespace
    pedido = SimpleNamespace(headers={}, client=None)
    sessao = main.questions_sessao(
        pedido, filtros={}, tamanho=0, embaralhar=False, modo="all",
        preset="", aluno="aparelho-s630", authorization="", db=db2)
    assert [x.id for x in sessao] == [boa2_id], sessao


if __name__ == "__main__":
    test_lista_questoes_blob_nao_derruba()
    test_sessao_questoes_blob_nao_derruba()
    print("S-630 OK")
