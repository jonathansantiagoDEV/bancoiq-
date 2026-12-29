"""S-521: sessao de estudo legada com segundos fora de tipo
(duracao/pausas/meta em texto "NaN"/"abc", NaN/Infinity float)
derrubava ou inflava o cronometro: sessao_out fazia conta crua
com o campo (TypeError com texto; NaN virava o teto de 12h pelo
min/max e meta Infinity saia no JSON, invalido p/ o navegador) e
o resumo somava o campo cru (TypeError com texto).

Texto numerico vale como numero (padrao S-509/S-510); lixo/NaN/
Infinity vale sem duracao provavel (None na leitura, 0 na soma),
nunca 12h inventadas. Sessao boa segue igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s521-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, SessaoEstudo  # noqa: E402
from app.services import sessoes_estudo as se  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def test_sessao_out_segundos_sujos_degradam_so_eles():
    suja = SessaoEstudo(
        owner_id="user:521", status="encerrada",
        iniciado_em=AGORA - timedelta(hours=1), encerrado_em=AGORA,
        pausas_segundos=float("nan"), duracao_segundos=float("nan"),
        meta_segundos=float("inf"))
    out = se.sessao_out(suja, AGORA)
    json.dumps(out, allow_nan=False)
    assert out["pausas_segundos"] == 0, out
    assert out["duracao_segundos"] is None, out
    assert out["meta_segundos"] is None, out

    texto = SessaoEstudo(
        owner_id="user:521", status="em_andamento",
        iniciado_em=AGORA - timedelta(minutes=30),
        pausas_segundos="abc", duracao_segundos="abc",
        meta_segundos="abc")
    out = se.sessao_out(texto, AGORA)
    assert out["decorrido_segundos"] == 1800, out
    assert out["duracao_segundos"] is None, out

    numerica = SessaoEstudo(
        owner_id="user:521", status="encerrada",
        iniciado_em=AGORA - timedelta(hours=1), encerrado_em=AGORA,
        pausas_segundos="120", duracao_segundos="3600",
        meta_segundos="10800")
    out = se.sessao_out(numerica, AGORA)
    assert out["pausas_segundos"] == 120, out
    assert out["duracao_segundos"] == 3600, out
    assert out["meta_segundos"] == 10800, out


def test_resumo_duracao_texto_legado_nao_derruba_nem_infla():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    for duracao in (3600, 1800):
        db.add(SessaoEstudo(owner_id="user:521", status="encerrada",
                            iniciado_em=AGORA - timedelta(hours=1),
                            duracao_segundos=duracao))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE sessoes_estudo SET duracao_segundos = 'NaN'"
            " WHERE duracao_segundos = 1800"))
    db.expire_all()
    resumo = se.resumo(db, "user:521", agora=AGORA)
    assert resumo["segundos_total"] == 3600, resumo
    assert resumo["sessoes_encerradas"] == 2, resumo


if __name__ == "__main__":
    test_sessao_out_segundos_sujos_degradam_so_eles()
    test_resumo_duracao_texto_legado_nao_derruba_nem_infla()
    print("S-521 OK")
