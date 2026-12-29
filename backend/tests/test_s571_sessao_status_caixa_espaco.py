"""S-571: sessao de estudo legada com status com caixa/espaco
(" Em_Andamento " / " encerrada ", gravado por cliente antigo)
sumia do cronometro: atual/resumo nao achavam a aberta (iniciar
abria uma segunda), encerrar nao fechava a aberta e a encerrada
nao somava no resumo. S-546 cobriu status BLOB na leitura e
S-545 a caixa do bloco do simulado — o status da sessao ficou.

Status normaliza caixa/espaco na leitura e na busca (padrao
S-545), sem apagar sessao; sessao boa segue igual e encerrar
continua idempotente.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s571-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, SessaoEstudo  # noqa: E402
from app.services import sessoes_estudo as ses  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
DONO = "user:571"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    aberta = SessaoEstudo(owner_id=DONO, status="em_andamento",
                          iniciado_em=AGORA - timedelta(hours=1),
                          pausas_segundos=0)
    encerrada = SessaoEstudo(owner_id=DONO, status="encerrada",
                             iniciado_em=AGORA - timedelta(hours=3),
                             encerrado_em=AGORA - timedelta(hours=2),
                             duracao_segundos=1800)
    db.add_all([aberta, encerrada])
    db.commit()
    ids = (aberta.id, encerrada.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE sessoes_estudo SET status = ' Em_Andamento '"
            " WHERE id = :i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE sessoes_estudo SET status = ' encerrada '"
            " WHERE id = :i"), {"i": ids[1]})
    db.expire_all()
    return db, ids


def test_status_caixa_nao_some_do_cronometro():
    db, (aberta_id, _encerrada_id) = _db()
    atual = ses.atual(db, DONO)
    assert atual is not None and atual.id == aberta_id, atual
    out = ses.sessao_out(atual, AGORA)
    json.dumps(out, allow_nan=False)
    assert out["status"] == "em_andamento", out
    assert out["decorrido_segundos"] == 3600, out
    resumo = ses.resumo(db, DONO, tz_offset_minutos=-180, agora=AGORA)
    assert resumo["sessoes_encerradas"] == 1, resumo
    assert resumo["segundos_total"] == 1800, resumo
    assert resumo["em_andamento"]["id"] == aberta_id, resumo
    # iniciar sem client_id retoma a aberta, nao abre segunda
    retomada, foi_retomada = ses.iniciar(db, DONO, agora=AGORA)
    assert foi_retomada is True and retomada.id == aberta_id, retomada
    assert db.query(SessaoEstudo).count() == 2


def test_encerrar_status_caixa_fecha_e_e_idempotente():
    db, (aberta_id, _encerrada_id) = _db()
    fechada = ses.encerrar(db, DONO, aberta_id, agora=AGORA)
    assert fechada.status == "encerrada", fechada.status
    assert fechada.duracao_segundos == 3600, fechada.duracao_segundos
    de_novo = ses.encerrar(db, DONO, aberta_id,
                           agora=AGORA + timedelta(hours=2))
    assert de_novo.duracao_segundos == 3600, de_novo.duracao_segundos
    historico = {s["id"]: s for s in ses.historico(db, DONO)}
    assert historico[aberta_id]["status"] == "encerrada", historico


if __name__ == "__main__":
    test_status_caixa_nao_some_do_cronometro()
    test_encerrar_status_caixa_fecha_e_e_idempotente()
    print("S-571 OK")
