"""S-582: progresso do MCP com legado fora de tipo derrubava a
ferramenta: duracao_segundos em texto ("3600"/"lixo", coluna
antiga sem tipo forte) estourava o min/max cru com TypeError e
disciplina BLOB saia crua em por_disciplina e derrubava o JSON
da resposta. S-385 clampou numero/futuro e S-521 normalizou a
duracao na sessao — o progresso do MCP ficou.

Texto numerico vale como numero (padrao S-521), lixo vale 0 e
disciplina nao-texto vale vazia, sem apagar tentativa/sessao.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s582-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import (Attempt, Base, Question, SessaoEstudo,  # noqa: E402
                        User)

AGORA = datetime.utcnow()


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    u = User(email="s582@e.com", name="S582", password_hash="x")
    db.add(u)
    db.flush()
    dono = f"user:{u.id}"
    q = Question(owner_id=dono, subject="Administrativo", topic="T",
                 statement="Q?", correct_option="A", option_a="a")
    db.add(q)
    db.flush()
    db.add(Attempt(owner_id=dono, question_id=q.id, is_correct=True))
    ontem = AGORA - timedelta(days=1)
    db.add_all([
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=1800),
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=1800),
        SessaoEstudo(owner_id=dono, status="encerrada",
                     iniciado_em=ontem, duracao_segundos=3600),
    ])
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET subject = X'4142' WHERE id = :q"),
            {"q": q.id})
        conn.execute(text(
            "UPDATE sessoes_estudo SET duracao_segundos = '1800'"
            " WHERE duracao_segundos = 1800"))
        conn.execute(text(
            "UPDATE sessoes_estudo SET duracao_segundos = 'lixo'"
            " WHERE duracao_segundos = 3600"))
    db.expire_all()
    return db, u


def test_progresso_duracao_texto_e_disciplina_blob():
    db, u = _db()
    out = mcp_connector._ferramenta_progresso(db, u, {})
    json.dumps(out, allow_nan=False)
    # 30 + 30 (texto numerico vale) + 0 (lixo), em minutos
    assert out["minutos_estudo_registrados"] == 60, out
    assert out["respostas"] == 1 and out["acertos"] == 1, out
    assert out["por_disciplina"][0]["disciplina"] == "", out
    assert out["por_disciplina"][0]["acertos"] == 1, out


if __name__ == "__main__":
    test_progresso_duracao_texto_e_disciplina_blob()
    print("S-582 OK")
