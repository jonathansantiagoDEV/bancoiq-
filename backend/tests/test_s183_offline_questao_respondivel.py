"""S-183 varredura 2026-12-24: offline so com questao respondivel.

montar_pacote e registrar_resposta so exigiam correct_option
nao-nulo. Questao legada/importada com gabarito fora de A-E
("F", " "), gabarito apontando alternativa vazia ou enunciado
vazio entrava no pacote offline e, se answer_verified, a
resposta virava erro garantido, poluindo estatistica/revisao
(mesma classe do S-182, fora do simulado). Gabarito minusculo
("a") e respondivel: normaliza para maiuscula. Invalida fora
do pacote (contada em excluidas_invalidas, aditivo) e, ao
registrar, nao acerta nem erra (None, como nao verificado) nem
devolve gabarito invalido para a tela.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, Question  # noqa: E402
from app.services import offline  # noqa: E402


def _db_com(questoes):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    criadas = []
    for kw in questoes:
        base = dict(owner_id="aluno:teste", subject="Direito Constitucional",
                    topic="Fundamentais", nivel="medio",
                    statement="Questao valida sobre direitos fundamentais?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True)
        base.update(kw)
        q = Question(**base)
        db.add(q)
        criadas.append(q)
    db.commit()
    return db, criadas


_CASOS = [
    {},  # valida
    {"statement": "Gabarito minusculo?", "correct_option": "a"},
    {"statement": "Gabarito fora de A-E?", "correct_option": "F"},
    {"statement": "Gabarito espaco?", "correct_option": " "},
    {"statement": "Gabarito em alternativa vazia?",
     "correct_option": "E", "option_e": "   "},
    {"statement": "   "},
]


def test_pacote_exclui_questao_impossivel():
    db, _ = _db_com(_CASOS)
    pacote = offline.montar_pacote(db, "aluno:teste")
    assert pacote["total"] == 2, [q["statement"] for q in pacote["questoes"]]
    assert [q["correct_option"] for q in pacote["questoes"]] == ["A", "A"]
    assert pacote["excluidas_invalidas"] == 4


def test_registrar_invalida_nao_erra_nem_acerta():
    db, qs = _db_com(_CASOS)
    for q in qs[2:]:  # F, espaco, alternativa vazia, enunciado vazio
        r = offline.registrar_resposta(
            db, "aluno:teste",
            {"question_id": q.id, "selected_option": "A",
             "client_id": f"s183-{q.id:04d}"})
        assert r["status"] == "sincronizada", r
        assert r["is_correct"] is None, (q.correct_option, r)
        assert r["correct_option"] is None, r
    tentativas = db.query(Attempt).all()
    assert len(tentativas) == 4
    assert all(t.is_correct is None for t in tentativas)


def test_registrar_minuscula_e_valida_intactas():
    db, qs = _db_com([
        {"statement": "Gabarito minusculo?", "correct_option": "a"},
        {"statement": "Valida gabarito B?", "correct_option": "B"},
    ])
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": qs[0].id, "selected_option": "A",
         "client_id": "s183-minuscula"})
    assert r["is_correct"] is True and r["correct_option"] == "A", r
    r = offline.registrar_resposta(
        db, "aluno:teste",
        {"question_id": qs[1].id, "selected_option": "A",
         "client_id": "s183-valida-b"})
    assert r["is_correct"] is False and r["correct_option"] == "B", r
