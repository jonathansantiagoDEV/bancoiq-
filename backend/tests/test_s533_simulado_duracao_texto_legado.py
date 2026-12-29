"""S-533: simulado legado com duracao_segundos fora de tipo
(texto "abc"/"10800", NaN float, fracionaria) derrubava
resumo/detalhe/historico e o reparo de prazo: duracao_efetiva
comparava o campo cru com 0 (TypeError com texto) e NaN passava
pelo min() ate o timedelta (ValueError). S-477 cobriu negativa,
S-463 iniciado extremo — o tipo ficou.

Texto numerico vale como numero (padrao S-509/S-521); lixo/NaN/
bool vale o padrao de 3h (como 0/NULL), nunca 500 nem prazo
inventado alem do teto legado. Duracao boa segue igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s533-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _simulado(duracao):
    return Simulado(id=1, owner_id="user:533", status="em_andamento",
                    iniciado_em=AGORA - timedelta(hours=1),
                    prazo_em=AGORA + timedelta(hours=2),
                    duracao_segundos=duracao)


def test_duracao_fora_de_tipo_degrada_so_ela():
    assert sim.duracao_efetiva(_simulado("10800")) == 10800
    assert sim.duracao_efetiva(_simulado(10800.9)) == 10800
    for lixo in ("abc", float("nan"), True, None, 0, -5):
        assert sim.duracao_efetiva(_simulado(lixo)) == sim.DURACAO_PADRAO, lixo
    # teto legado continua valendo p/ texto numerico gigante
    assert sim.duracao_efetiva(_simulado("99999")) == sim.DURACAO_LEGADO_MAX
    assert sim.duracao_efetiva(_simulado(12600)) == 12600


def test_resumo_e_reparo_com_duracao_texto():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    s = Simulado(owner_id="user:533", status="em_andamento",
                 iniciado_em=AGORA - timedelta(hours=1),
                 prazo_em=AGORA + timedelta(hours=10),
                 duracao_segundos=10800)
    db.add(s)
    db.commit()
    sid = s.id
    with engine.begin() as conn:
        conn.execute(text("UPDATE simulados SET duracao_segundos = 'abc'"
                          " WHERE id = :a"), {"a": sid})
    db.expire_all()
    s = db.get(Simulado, sid)
    out = sim.resumo(db, s, AGORA)
    json.dumps(out, allow_nan=False)
    assert out["duracao_segundos"] == sim.DURACAO_PADRAO, out
    # prazo gravado alem de iniciado + duracao efetiva corta no teto
    assert out["prazo_em"] == (AGORA + timedelta(hours=2)).isoformat() + "Z", out
    reparado = sim.reparar_prazo(db, s)
    assert reparado.prazo_em == AGORA + timedelta(hours=2), reparado.prazo_em


if __name__ == "__main__":
    test_duracao_fora_de_tipo_degrada_so_ela()
    test_resumo_e_reparo_com_duracao_texto()
    print("S-533 OK")
