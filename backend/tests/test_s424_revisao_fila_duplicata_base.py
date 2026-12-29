"""S-424: fila de revisao contava a copia pessoal + a da base.

Errar nas duas copias (mesmo enunciado, S-343/S-378) cria duas
linhas de RevisaoEspacada; o cockpit deduplica, mas revisao.fila
nao: vencidas/total/concluidas dobravam e o Hoje (que le a fila)
mostrava a mesma questao duas vezes. Ativa vence concluida e
entre ativas fica a de vencimento mais antigo, igual ao cockpit.
Copia invalida nao esconde a gemea valida (padrao S-312).
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)


def _db(linhas):
    """linhas: [(owner, gabarito, vencimento, concluida), ...] copias
    do mesmo enunciado."""
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    for owner, gab, venc, concl in linhas:
        q = Question(owner_id=owner, subject="Direito Constitucional",
                     topic="Direitos fundamentais", nivel="medio",
                     statement="Qual o prazo da LAI?",
                     option_a="20 dias", option_b="30 dias",
                     correct_option=gab, answer_verified=True,
                     needs_review=False, arquivada=False)
        db.add(q)
        db.flush()
        db.add(RevisaoEspacada(owner_id="user:1", question_id=q.id,
                               etapa=0, vencimento=venc,
                               concluida=concl))
    db.commit()
    return db


def test_duas_ativas_vencidas_contam_uma():
    db = _db([("user:1", "A", AGORA - timedelta(days=2), False),
              ("local-dev", "A", AGORA - timedelta(days=1), False)])
    f = revisao.fila(db, "user:1", AGORA)
    assert f["vencidas"] == 1 and f["total_fila"] == 1, f
    assert len(f["questoes"]) == 1, f


def test_ativa_vence_concluida_e_concluidas_nao_dobram():
    db = _db([("user:1", "A", AGORA - timedelta(days=30), True),
              ("local-dev", "A", AGORA - timedelta(days=1), False)])
    f = revisao.fila(db, "user:1", AGORA)
    assert f["vencidas"] == 1 and f["concluidas"] == 0, f
    db = _db([("user:1", "A", AGORA - timedelta(days=30), True),
              ("local-dev", "A", AGORA - timedelta(days=20), True)])
    f = revisao.fila(db, "user:1", AGORA)
    assert f["concluidas"] == 1 and f["total_fila"] == 0, f


def test_copia_invalida_nao_esconde_gemea_valida():
    db = _db([("user:1", "F", AGORA - timedelta(days=2), False),
              ("local-dev", "A", AGORA - timedelta(days=1), False)])
    f = revisao.fila(db, "user:1", AGORA)
    assert f["vencidas"] == 1 and len(f["questoes"]) == 1, f


if __name__ == "__main__":
    test_duas_ativas_vencidas_contam_uma()
    test_ativa_vence_concluida_e_concluidas_nao_dobram()
    test_copia_invalida_nao_esconde_gemea_valida()
    print("S-424 OK")
