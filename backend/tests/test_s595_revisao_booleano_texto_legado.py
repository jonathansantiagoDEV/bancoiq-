"""S-595: booleano legado em texto ("false"/"true" de coluna
antiga sem tipo forte) na revisao era lido pelo ORM como True
sempre (bool("false")): erro gravado "false" contava acerto na
estatistica (100%), nao entrava na fila pelo backfill, acerto
vencido nao avancava (concluida "false" lia concluida) e a
concluida "true" voltava para a fila ativa, pois nao casa o
is_(True) do SQL. S-569 normalizou a marcada do simulado no
helper — a leitura crua da revisao ficou.

Leitura pelo CAST p/ texto + helper explicito: afirmativo/
negativo vale, resto (2, lixo) vale sem acerto/erro provavel,
sem apagar tentativa nem linha da fila.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s595-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, Base, Question,  # noqa: E402
                        RevisaoEspacada)
from app.services import revisao as rev  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:595"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado in ("Questao erro texto?", "Questao concluida texto?",
                      "Questao lixo?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True)
        db.add(q)
        db.commit()
        qids.append(q.id)
    # q1: erro antigo sem linha na fila; q2: concluida; q3: lixo
    db.add(Attempt(owner_id=DONO, question_id=qids[0], is_correct=False,
                   created_at=AGORA - timedelta(days=2)))
    db.add(Attempt(owner_id=DONO, question_id=qids[2], is_correct=True,
                   created_at=AGORA - timedelta(days=2)))
    db.add(RevisaoEspacada(owner_id=DONO, question_id=qids[1], etapa=3,
                           vencimento=AGORA - timedelta(days=1),
                           erros=1, acertos_seguidos=4, concluida=True))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE attempts SET is_correct = 'false'"
            " WHERE question_id = :q"), {"q": qids[0]})
        conn.execute(text(
            "UPDATE attempts SET is_correct = 2"
            " WHERE question_id = :q"), {"q": qids[2]})
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida = 'true'"
            " WHERE question_id = :q"), {"q": qids[1]})
    db.expire_all()
    return db, qids


def test_erro_texto_conta_erro_e_entra_na_fila():
    db, qids = _db()
    stats = rev.estatisticas_assuntos(db, DONO)
    json.dumps(stats, allow_nan=False)
    # so o erro provavel conta; o 2 (lixo) nao vira acerto
    assert stats["attempts"] == 1 and stats["correct"] == 0, stats
    assert stats["wrong"] == 1 and stats["accuracy"] == 0, stats
    fila = rev.fila(db, DONO, AGORA)
    assert fila["vencidas"] == 1 and fila["total_fila"] == 1, fila
    assert fila["questoes"][0]["id"] == qids[0], fila
    # concluida "true" em texto conta concluida, nao volta p/ ativa
    assert fila["concluidas"] == 1, fila


def test_acerto_avanca_com_concluida_false_texto():
    db, qids = _db()
    rev.fila(db, DONO, AGORA)  # backfill cria a linha da q1
    with db.bind.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida = 'false'"
            " WHERE question_id = :q"), {"q": qids[0]})
    db.expire_all()
    out = rev.registrar_resultado(db, DONO, qids[0], True, AGORA)
    assert out is not None and out["na_fila"] is True, out
    assert out["etapa"] == 1, out


if __name__ == "__main__":
    test_erro_texto_conta_erro_e_entra_na_fila()
    test_acerto_avanca_com_concluida_false_texto()
    print("S-595 OK")
