"""S-262: copia respondida nao vira questao nova no simulado.

A mesma questao pode existir em duas linhas (acervo pessoal + base
compartilhada). O dedupe por enunciado normalizado mantem uma copia
(ex.: a oficial da base) e descarta a pessoal ja respondida; como
"respondidas" era so por question_id, a copia mantida contava como
nao_respondidas e ganhava prioridade de questao nova. A resposta tem
de propagar pela chave do enunciado normalizado (curadoria.norm).
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, Question  # noqa: E402
from app.services import simulado  # noqa: E402

DONO = "aluno:teste"
BASE = "base-compartilhada"


def _db(com_tentativa=True):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    comum = dict(subject="Direito Constitucional", topic="Fundamentais",
                 nivel="superior", option_a="certa", option_b="b",
                 option_c="c", option_d="d", option_e="e",
                 correct_option="A", answer_verified=True)
    pessoal = Question(owner_id=DONO, fonte="material_john",
                       statement="Questao repetida sobre direitos fundamentais?",
                       **comum)
    base = Question(owner_id=BASE, fonte="oficial_fcc",
                    statement="QUESTÃO repetida sobre direitos fundamentais!",
                    **comum)
    db.add_all([pessoal, base])
    db.commit()
    if com_tentativa:
        # tentativa so na copia pessoal (a que o dedupe descarta)
        db.add(Attempt(owner_id=DONO, question_id=pessoal.id,
                       selected_option="A", is_correct=True))
        db.commit()
    return db, pessoal, base


def test_copia_mantida_nao_conta_como_nova():
    db, pessoal, base = _db(com_tentativa=True)
    escolhidas, composicao = simulado.montar(
        db, DONO, [DONO, BASE], rng=random.Random(1))
    assert len(escolhidas) == 1, [q.id for q, _ in escolhidas]
    assert escolhidas[0][0].id == base.id  # dedupe mantem a oficial
    assert composicao["duplicadas_removidas"] == 1
    # respondida na copia pessoal = respondida tambem na mantida
    assert composicao["nao_respondidas"] == 0, composicao


def test_sem_tentativa_continua_nova():
    db, _pessoal, _base = _db(com_tentativa=False)
    _escolhidas, composicao = simulado.montar(
        db, DONO, [DONO, BASE], rng=random.Random(1))
    assert composicao["nao_respondidas"] == 1, composicao


if __name__ == "__main__":
    test_copia_mantida_nao_conta_como_nova()
    test_sem_tentativa_continua_nova()
    print("s262 ok")
