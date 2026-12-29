"""S-428: revisao com datetime aware (Postgres timestamptz) nao
pode derrubar a fila com TypeError (classe S-387 do cockpit,
sondado na frente C da varredura 28/12).

No Postgres o vencimento/created_at volta aware e o agora interno
e naive (utcnow): comparar os dois estoura. vencimento e NOT NULL
no modelo; a guarda de None no codigo e so defensiva.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)
AGORA_AWARE = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


def _db(vencimento, etapa=0):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Direitos fundamentais", nivel="medio",
                 statement="Qual o prazo da LAI?",
                 option_a="20 dias", option_b="30 dias",
                 correct_option="A", answer_verified=True,
                 needs_review=False, arquivada=False)
    db.add(q)
    db.flush()
    db.add(RevisaoEspacada(owner_id="user:1", question_id=q.id,
                           etapa=etapa, vencimento=vencimento,
                           concluida=False))
    db.commit()
    return db, q.id


def test_fila_agora_aware():
    db, _ = _db(AGORA - timedelta(days=1))
    f = revisao.fila(db, "user:1", AGORA_AWARE)
    assert f["vencidas"] == 1, f
    db, _ = _db(AGORA + timedelta(days=1))
    f = revisao.fila(db, "user:1", AGORA_AWARE)
    assert f["vencidas"] == 0 and f["total_fila"] == 1, f


def test_registrar_aware_avanca():
    db, qid = _db(AGORA - timedelta(days=1))
    r = revisao.registrar_resultado(db, "user:1", qid, True, AGORA_AWARE)
    assert r and r["etapa"] == 1 and r["vencimento"], r


def test_garantir_fila_agora_aware():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Direitos fundamentais", nivel="medio",
                 statement="Qual o prazo da LAI?",
                 option_a="20 dias", option_b="30 dias",
                 correct_option="A", answer_verified=True,
                 needs_review=False, arquivada=False)
    db.add(q)
    db.flush()
    db.add(Attempt(owner_id="user:1", question_id=q.id, is_correct=False,
                   created_at=AGORA - timedelta(days=5)))
    db.commit()
    assert revisao.garantir_fila(db, "user:1", AGORA_AWARE) == 1
    f = revisao.fila(db, "user:1", AGORA_AWARE)
    assert f["vencidas"] == 1, f


if __name__ == "__main__":
    test_fila_agora_aware()
    test_registrar_aware_avanca()
    test_garantir_fila_agora_aware()
    print("S-428 OK")
