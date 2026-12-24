"""S-182 varredura 2026-12-24: simulado so com questao respondivel.

montar() so exigia correct_option nao-nulo e answer_verified.
Questao legada/importada com gabarito fora de A-E ("F", " ", "a"
minusculo — a resposta gravada e maiuscula e nunca iguala),
gabarito apontando alternativa vazia ou enunciado vazio entrava
na prova: impossivel acertar, contava como erro na entrega e
poluia estatistica/revisao. Sem corpo respondível, fora do pool
(contada em composicao["excluidas_invalidas"], aditivo).
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Question  # noqa: E402
from app.services import simulado  # noqa: E402


def _db_com(questoes):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    for kw in questoes:
        base = dict(owner_id="aluno:teste", subject="Direito Constitucional",
                    topic="Fundamentais", nivel="superior",
                    statement="Questao valida sobre direitos fundamentais?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, fonte="oficial_fcc")
        base.update(kw)
        db.add(Question(**base))
    db.commit()
    return db


def test_montar_exclui_questao_impossivel():
    db = _db_com([
        {},  # valida
        {"statement": "Gabarito fora de A-E?", "correct_option": "F"},
        {"statement": "Gabarito minusculo?", "correct_option": "a"},
        {"statement": "Gabarito espaco?", "correct_option": " "},
        {"statement": "Gabarito em alternativa vazia?",
         "correct_option": "E", "option_e": "   "},
        {"statement": "   "},
    ])
    escolhidas, composicao = simulado.montar(
        db, "aluno:teste", "aluno:teste", rng=random.Random(1))
    assert len(escolhidas) == 1, [q.statement for q, _ in escolhidas]
    assert escolhidas[0][0].correct_option == "A"
    assert composicao["excluidas_invalidas"] == 5


def test_montar_valida_intacta():
    db = _db_com([
        {"statement": f"Questao valida numero {i} sobre a CF?",
         "correct_option": letra}
        for i, letra in enumerate("ABCDE")])
    escolhidas, composicao = simulado.montar(
        db, "aluno:teste", "aluno:teste", rng=random.Random(1))
    assert len(escolhidas) == 5
    assert composicao["excluidas_invalidas"] == 0
