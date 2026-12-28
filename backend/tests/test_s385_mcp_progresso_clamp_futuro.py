"""S-385: progresso do MCP somava duracao_segundos crua: sessao
futura, negativa ou >12h de legado entrava inteira (6120 min no
exemplo) e acerto com cast(is_correct) legado 2 virava 2 acertos
e 200%. Correcao no padrao S-167/S-287: clamp 0..12h por sessao,
inicio no futuro fora, acertos clampados em [0, respostas].
Status nao muda (abandonada/em andamento com duracao registrada
seguem contando, como no S-364).
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import (Attempt, Base, Question, SessaoEstudo,  # noqa: E402
                        User)

AGORA = datetime.utcnow()


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    u = User(email="a@e.com", name="A", password_hash="x")
    db.add(u)
    db.flush()
    dono = f"user:{u.id}"
    q = Question(owner_id=dono, subject="Administrativo", topic="T",
                 statement="Q?", correct_option="A", option_a="a")
    db.add(q)
    db.flush()
    db.add(Attempt(owner_id=dono, question_id=q.id, is_correct=True))
    db.commit()
    db.execute(text("UPDATE attempts SET is_correct = 2"))  # legado
    ontem = AGORA - timedelta(days=1)
    db.add_all([
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=3600),
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=-7200),
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=100 * 3600),
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=AGORA + timedelta(days=30),
                     duracao_segundos=3600),
        SessaoEstudo(owner_id=dono, status="abandonada",
                     iniciado_em=ontem, duracao_segundos=3600),
        SessaoEstudo(owner_id=dono, status="em_andamento",
                     iniciado_em=AGORA, duracao_segundos=3600),
        # outra conta nunca entra
        SessaoEstudo(owner_id="user:999", status="encerrada",
                     iniciado_em=ontem, duracao_segundos=3600),
    ])
    db.commit()
    return db, u


def test_progresso_clamp_e_futuro():
    db, u = _db()
    out = mcp_connector._ferramenta_progresso(db, u, {})
    # 60 valida + 0 negativa + 720 (100h clamp 12h) + 60 abandonada
    # + 60 em andamento; futura e outra conta fora
    assert out["minutos_estudo_registrados"] == 900, out
    assert out["respostas"] == 1 and out["acertos"] == 1, out
    assert out["acerto_pct"] == 100, out
    assert out["por_disciplina"][0]["acertos"] == 1, out
    assert out["por_disciplina"][0]["acerto_pct"] == 100, out


if __name__ == "__main__":
    test_progresso_clamp_e_futuro()
    print("S-385 OK")
