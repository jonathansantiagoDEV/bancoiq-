"""S-628: datetime aware legado no extremo do calendario
(9999-12-31 23:59-03:00 / 0001-01-01 00:30+03:00, timestamptz do
Postgres) derrubava o _sem_tz do main e dos agents com
OverflowError: astimezone(UTC) sai da faixa do datetime. O S-568
clampou os quatro servicos (revisao/simulado/sessoes/cockpit) —
main (_usuario_out no login/me, destaques, lei seca) e agents
(lease no responder) ficaram com a conversao crua.

Extremo vale o limite do calendario (max/min, sem inventar data
alem dele), igual ao S-568; aware normal converte igual.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s628-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import agents, main  # noqa: E402

MAX_AWARE = datetime(9999, 12, 31, 23, 59,
                     tzinfo=timezone(timedelta(hours=-3)))
MIN_AWARE = datetime(1, 1, 1, 0, 30,
                     tzinfo=timezone(timedelta(hours=3)))
AGORA = datetime(2026, 12, 30, 12, 0)


def test_sem_tz_extremo_clampa_main_e_agents():
    for modulo in (main, agents):
        assert modulo._sem_tz(MAX_AWARE) == datetime.max, modulo
        assert modulo._sem_tz(MIN_AWARE) == datetime.min, modulo
        assert modulo._sem_tz(datetime(
            2026, 12, 30, 9, 0,
            tzinfo=timezone(timedelta(hours=-3)))) == AGORA, modulo
        assert modulo._sem_tz(AGORA) == AGORA, modulo
        assert modulo._sem_tz(None) is None, modulo


def test_usuario_out_created_at_aware_extremo():
    usuario = SimpleNamespace(
        id=628, email="s628@e.com", name="S628", tema="automatico",
        created_at=MAX_AWARE, foto_perfil="", termos_versao="",
        termos_aceitos_em=None, concurso_json="")
    out = main._usuario_out(usuario)
    assert out.criado_em == datetime.max.isoformat() + "Z", out


if __name__ == "__main__":
    test_sem_tz_extremo_clampa_main_e_agents()
    test_usuario_out_created_at_aware_extremo()
    print("S-628 OK")
