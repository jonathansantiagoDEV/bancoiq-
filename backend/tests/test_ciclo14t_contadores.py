"""Contadores consistentes: /attempts/resumo devolve respondidas/erros
pela última tentativa e os indicadores do Hoje contam questões de hoje
pela data real no fuso do aluno (America/Fortaleza)."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main
from app.models import Attempt, Base, Question
from app.services import cockpit


def test_resumo_e_contador_de_hoje():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id="local-dev", subject="Direito Constitucional",
                 topic="Direitos fundamentais", statement="Falsa?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A")
    db.add(q); db.commit(); db.refresh(q)
    # 18/12 01:00 UTC = 17/12 22:00 Fortaleza: conta como 17/12
    db.add(Attempt(owner_id="aluno:contadores", question_id=q.id,
                   selected_option="B", is_correct=False,
                   created_at=datetime(2026, 12, 18, 1, 0)))
    db.commit()
    resumo = main.resumo_tentativas(aluno="aluno:contadores", db=db)
    assert resumo == {"answered_ids": [q.id], "error_ids": [q.id]}, resumo
    hoje = cockpit.hoje(db, "aluno:contadores",
                        agora=datetime(2026, 12, 18, 1, 30),
                        tz_offset_minutos=-180)
    assert hoje["data"] == "2026-12-17", hoje["data"]
    assert hoje["indicadores"]["questoes_hoje"] == 1, hoje["indicadores"]
    assert hoje["indicadores"]["tentativas"] == 1, hoje["indicadores"]
