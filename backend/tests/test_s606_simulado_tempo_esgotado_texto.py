"""S-606: tempo_esgotado legado em texto ("false" de coluna
antiga sem tipo forte) era lido pelo ORM como True sempre
(bool("false")) e saia pelo bool() cru do resumo/resultado:
prova entregue no prazo aparecia como tempo esgotado para
sempre. S-569 normalizou a marcada do item no helper — o
tempo_esgotado da prova ficou (e helper so nao basta: o ORM
ja converteu "false" em True antes dele).

Leitura pelo CAST p/ texto + helper afirmativo (padrao S-595):
"false"/0/lixo vale False, "true"/1 vale True, sem apagar a
prova nem inventar esgotamento.
"""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s606-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)


def _db(valor):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    s = Simulado(owner_id="user:606", status="entregue",
                 iniciado_em=AGORA, prazo_em=AGORA, entregue_em=AGORA,
                 duracao_segundos=10800, tempo_usado_segundos=3600,
                 tempo_esgotado=False)
    db.add(s)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE simulados SET tempo_esgotado = :v"
                          " WHERE id = :s"), {"v": valor, "s": s.id})
    db.expire_all()
    return db, db.get(Simulado, s.id)


def test_tempo_esgotado_texto_false_nao_esgota():
    for valor, esperado in (("false", False), ("true", True),
                            (0, False), (1, True), (2, False),
                            ("lixo", False)):
        db, s = _db(valor)
        resumo = sim.resumo(db, s, AGORA)
        json.dumps(resumo, allow_nan=False)
        assert resumo["tempo_esgotado"] is esperado, (valor, resumo)
        detalhe = sim.detalhe(db, s, AGORA)
        assert detalhe["resultado"]["tempo_esgotado"] is esperado, (
            valor, detalhe)


if __name__ == "__main__":
    test_tempo_esgotado_texto_false_nao_esgota()
    print("S-606 OK")
