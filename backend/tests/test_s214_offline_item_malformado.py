"""S-214 varredura 2026-12-24/25: sincronizacao offline sem
defesa de tipo no servico (mesma classe S-196/S-202..S-213).

Item nao-dict no lote derrubava a sincronizacao inteira
(r.get), timed_out="false"/lista virava bool() True e marcava
acerto como erro, question_id=true casava a questao 1 e
client_id/selected_option nao-texto viravam repr via str().
A rota usa AttemptIn tipado (pydantic barra parte), mas o
servico e defesa em profundidade: item malformado e recusado
sem derrubar o lote, timed_out so liga com true explicito,
question_id so int nao-bool (ou texto de digitos) e
client_id/letra so texto.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, Question  # noqa: E402
from app.services import offline  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(owner_id="aluno:teste", subject="Direito Constitucional",
                 topic="Fundamentais", nivel="medio",
                 statement="Questao valida?",
                 option_a="certa", option_b="b", option_c="c",
                 option_d="d", option_e="e", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    return db, q


def test_item_nao_dict_nao_derruba_lote():
    db, q = _db()
    r = offline.sincronizar(db, "aluno:teste", [
        "lixo",
        {"question_id": q.id, "selected_option": "A",
         "client_id": "s214-boa-0001"},
        ["tambem", "lixo"],
        None,
    ])
    assert r["sincronizadas"] == 1, r
    assert len(r["recusadas"]) == 3, r
    assert db.query(Attempt).count() == 1


def test_timed_out_so_true_explicito():
    db, q = _db()
    for i, valor in enumerate(["false", ["false"], 0, ""]):
        r = offline.registrar_resposta(
            db, "aluno:teste",
            {"question_id": q.id, "selected_option": "A",
             "client_id": f"s214-timeout-{i}", "timed_out": valor})
        assert r["is_correct"] is True, (valor, r)
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": q.id, "selected_option": "A",
         "client_id": "s214-timeout-true", "timed_out": True})
    assert r["is_correct"] is False, r
    assert [t.timed_out for t in db.query(Attempt).all()] == \
        [False, False, False, False, True]


def test_question_id_bool_nao_casa_questao_1():
    db, q = _db()
    assert q.id == 1
    for valor in [True, 1.0, [1], {"id": 1}]:
        r = offline.registrar_resposta(
            db, "aluno:teste",
            {"question_id": valor, "selected_option": "A",
             "client_id": "s214-qid-bool"})
        assert r["status"] == "recusada", (valor, r)
    assert db.query(Attempt).count() == 0


def test_client_id_e_letra_nao_texto_recusados_sem_repr():
    db, q = _db()
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": q.id, "selected_option": "A",
         "client_id": ["s214"]})
    assert r["status"] == "recusada", r
    assert "['" not in str(r), r
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": q.id, "selected_option": ["A"],
         "client_id": "s214-letra-lista"})
    assert r["status"] == "recusada", r
    assert db.query(Attempt).count() == 0


def test_elapsed_bool_e_respondido_nao_texto_nao_quebram():
    db, q = _db()
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": q.id, "selected_option": "A",
         "client_id": "s214-elapsed-bool", "elapsed_seconds": True,
         "respondido_em": ["2026-12-25"]})
    assert r["status"] == "sincronizada" and r["is_correct"] is True, r
    assert db.query(Attempt).first().elapsed_seconds == 0
