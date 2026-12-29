"""S-426: respondido_em no futuro (relogio do aparelho adiantado)
era aceito ate agora+1 dia e envenenava a sincronizacao.

A tentativa futura virava "posterior" para sempre naquele dia:
resposta real seguinte caia em fora_de_ordem (S-247) e nao mexia
em fila/card, e a ultima pratica ficava no futuro. Padrao dos
clamps de futuro (S-287/S-385): instante futuro corta em agora,
sem recusar a resposta.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question, RevisaoEspacada  # noqa: E402
from app.services import offline  # noqa: E402

DONO = "aluno:teste"
AGORA = datetime(2026, 12, 28, 12, 0)


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Fundamentais", nivel="medio",
                 statement="Questao valida?",
                 option_a="certa", option_b="b", option_c="c",
                 option_d="d", option_e="e", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    return db, q


def test_futuro_corta_em_agora_e_nao_bloqueia_resposta_real():
    db, q = _db()
    futuro = AGORA + timedelta(hours=23)
    r = offline.registrar_resposta(
        db, DONO,
        {"question_id": q.id, "selected_option": "A",
         "client_id": "s426-futuro-01",
         "respondido_em": futuro.isoformat() + "Z"},
        agora=AGORA)
    db.commit()
    assert r["status"] == "sincronizada", r
    tentativa = db.query(Attempt).one()
    assert tentativa.created_at <= AGORA, tentativa.created_at
    # erro real logo depois tem de mexer na fila, nao cair em
    # fora_de_ordem por causa do relogio adiantado
    r = offline.registrar_resposta(
        db, DONO,
        {"question_id": q.id, "selected_option": "B",
         "client_id": "s426-real-0001",
         "respondido_em": AGORA.isoformat() + "Z"},
        agora=AGORA)
    db.commit()
    assert r["fora_de_ordem"] is False, r
    linha = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=q.id).one()
    assert linha.erros == 1, linha.erros


if __name__ == "__main__":
    test_futuro_corta_em_agora_e_nao_bloqueia_resposta_real()
    print("S-426 OK")
