"""S-717: datas legadas fora de tipo no progresso do MCP:
vencimento/iniciado_em gravados como texto lixo/BLOB em
coluna antiga estouravam no processador DateTime do
SQLAlchemy (ValueError/TypeError) antes de qualquer guarda, e
aware no extremo do calendario (9999...-03:00) estourava o
astimezone cru — a ferramenta progresso_resumo inteira caia.
S-582 saneou duracao/disciplina e S-629 a concluida em texto;
as datas ficaram crus (o S-628 clampou main/agents, nao o
MCP).

Leitura pelo CAST p/ texto + parse com guarda (padrao
S-641): data de verdade vale (aware converte/clampa no
limite), lixo/BLOB vale ausente — revisao sem vencimento
provavel nao conta vencida e sessao sem inicio provavel nao
e futura, sem apagar linha nenhuma.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s717-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import (Base, Question, RevisaoEspacada,  # noqa: E402
                        SessaoEstudo, User)

AGORA = datetime.utcnow()


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    u = User(email="s717@e.com", name="S717", password_hash="x")
    db.add(u)
    db.flush()
    dono = f"user:{u.id}"
    ontem = AGORA - timedelta(days=1)
    qids = []
    for i in range(5):
        q = Question(owner_id=dono, subject="Administrativo",
                     topic="T", statement=f"Q{i} s717?",
                     correct_option="A", option_a="a")
        db.add(q)
        db.flush()
        qids.append(q.id)
        db.add(RevisaoEspacada(owner_id=dono, question_id=q.id,
                               etapa=0, vencimento=ontem,
                               concluida=False))
        db.add(SessaoEstudo(owner_id=dono, status="encerrada",
                            iniciado_em=ontem, duracao_segundos=1800))
    db.commit()
    revisoes = [r.id for r in db.query(RevisaoEspacada)
                .order_by(RevisaoEspacada.id).all()]
    sessoes = [s.id for s in db.query(SessaoEstudo)
               .order_by(SessaoEstudo.id).all()]
    # linha 0 fica boa (ontem); 1 lixo, 2 BLOB, 3 extremo max,
    # 4 extremo min — nas duas tabelas
    valores = [None, "'lixo'", "X'6c69786f'",
               "'9999-12-31 23:59:00-03:00'",
               "'0001-01-01 00:30:00+03:00'"]
    with engine.begin() as conn:
        for rid, sid, valor in zip(revisoes, sessoes, valores):
            if valor is None:
                continue
            conn.execute(text(
                f"UPDATE revisao_espacada SET vencimento={valor}"
                " WHERE id=:i"), {"i": rid})
            conn.execute(text(
                f"UPDATE sessoes_estudo SET iniciado_em={valor}"
                " WHERE id=:i"), {"i": sid})
    db.expire_all()
    return db, u


def test_progresso_datas_legado_nao_derruba():
    db, u = _db()
    out = mcp_connector._ferramenta_progresso(db, u, {})
    json.dumps(out, allow_nan=False)
    # vencidas: ontem + extremo min; lixo/BLOB sem vencimento
    # provavel e extremo max nao contam
    assert out["revisoes_vencidas"] == 2, out
    # minutos: ontem + lixo + BLOB + extremo min (30 cada);
    # extremo max e inicio no futuro, fora
    assert out["minutos_estudo_registrados"] == 120, out


if __name__ == "__main__":
    test_progresso_datas_legado_nao_derruba()
    print("S-717 OK")
