"""S-007: questão nova sem banca informada não nasce FCC.

O site é para qualquer concurso. exam_board tinha default "FCC" no
modelo e no QuestionOut: questão importada/gerada sem banca ganhava
o selo e o contador da FCC sem ser de prova oficial dela (a limpeza
existente só cobre fonte inedita/material_john num backfill).
Vazio = não informado, nunca inventado — igual orgao/cargo/nivel.
Banca informada explicitamente (oficial FCC) segue intacta.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question
from app.schemas import QuestionOut


def test_questao_sem_banca_nao_nasce_fcc():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    sem_banca = Question(owner_id="dono", statement="Texto genérico")
    oficial = Question(owner_id="dono", statement="Texto oficial",
                       fonte="oficial_fcc", exam_board="FCC", year=2023)
    db.add_all([sem_banca, oficial])
    db.commit()
    db.refresh(sem_banca)
    db.refresh(oficial)
    assert sem_banca.exam_board == "", sem_banca.exam_board
    assert oficial.exam_board == "FCC"


def test_question_out_sem_banca_nao_inventa_fcc():
    out = QuestionOut(id=1, subject="S", topic="T", statement="x",
                      option_a="a", option_b="b", option_c="c",
                      option_d="d", option_e="e")
    assert out.exam_board == "", out.exam_board


if __name__ == "__main__":
    test_questao_sem_banca_nao_nasce_fcc()
    test_question_out_sem_banca_nao_inventa_fcc()
    print("S-007 OK")
