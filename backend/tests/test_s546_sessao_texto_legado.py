"""S-546: sessao de estudo legada com campo de texto fora de tipo
(disciplina/topico/client_id/tipo/status BLOB de coluna antiga sem
tipo forte) derrubava atual/historico/resumo na serializacao:
sessao_out devolvia os bytes crus (TypeError no JSON). S-521 cobriu
os segundos legados — os textos ficaram.

Nao-texto vale vazio (client_id None, tipo o padrao cronometro),
sem apagar a sessao. Sessao boa segue igual, com decorrido.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s546-")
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


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for client_id, disciplina in (("suja1234", "Direito Constitucional"),
                                  ("boa12345", "Língua Portuguesa")):
        s = SessaoEstudo(owner_id="user:546", client_id=client_id,
                         tipo="cronometro", disciplina=disciplina,
                         topico="Art. 5", status="em_andamento",
                         iniciado_em=AGORA - timedelta(hours=1),
                         pausas_segundos=0)
        db.add(s)
        db.commit()
        ids.append(s.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE sessoes_estudo SET client_id = X'4142',"
            " tipo = X'4142', disciplina = X'4142',"
            " topico = X'4142', status = X'4142' WHERE id = :i"),
            {"i": ids[0]})
    db.expire_all()
    return db, ids


def test_sessao_out_texto_sujo_degrada_so_ele():
    db, (suja, boa) = _db()
    out = ses.sessao_out(db.get(SessaoEstudo, suja), AGORA)
    json.dumps(out, allow_nan=False)
    assert out["client_id"] is None, out
    assert out["tipo"] == "cronometro", out
    assert out["disciplina"] == "" and out["topico"] == "", out
    assert out["status"] == "", out
    out = ses.sessao_out(db.get(SessaoEstudo, boa), AGORA)
    json.dumps(out, allow_nan=False)
    assert out["disciplina"] == "Língua Portuguesa", out
    assert out["status"] == "em_andamento", out
    assert out["decorrido_segundos"] == 3600, out


def test_historico_com_sessao_suja_nao_derruba():
    db, _ids = _db()
    historico = ses.historico(db, "user:546")
    json.dumps(historico, allow_nan=False)
    assert len(historico) == 2, historico


if __name__ == "__main__":
    test_sessao_out_texto_sujo_degrada_so_ele()
    test_historico_com_sessao_suja_nao_derruba()
    print("S-546 OK")
