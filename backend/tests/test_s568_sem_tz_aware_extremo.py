"""S-568: datetime aware legado no extremo do calendario
(9999-12-31 23:59-03:00 / 0001-01-01 00:30+03:00, timestamptz do
Postgres) derrubava fila/simulado/cronometro/Hoje com
OverflowError no _sem_tz: astimezone(UTC) sai da faixa do
datetime. S-432 cobriu a data extrema vinda do cliente e S-556 a
naive gravada — a aware gravada ficou, nos quatro servicos.

Extremo vale o limite do calendario (max/min, sem inventar data
alem dele): continua futuro/passado para comparar, nunca 500.
Aware normal converte igual.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s568-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.models import SessaoEstudo, Simulado  # noqa: E402
from app.services import cockpit, revisao, sessoes_estudo, simulado  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
MAX_AWARE = datetime(9999, 12, 31, 23, 59,
                     tzinfo=timezone(timedelta(hours=-3)))
MIN_AWARE = datetime(1, 1, 1, 0, 30,
                     tzinfo=timezone(timedelta(hours=3)))


def test_sem_tz_extremo_clampa_nos_quatro_servicos():
    for modulo in (revisao, simulado, sessoes_estudo, cockpit):
        assert modulo._sem_tz(MAX_AWARE) == datetime.max, modulo
        assert modulo._sem_tz(MIN_AWARE) == datetime.min, modulo
        # aware normal e naive seguem iguais
        assert modulo._sem_tz(datetime(
            2026, 12, 29, 9, 0,
            tzinfo=timezone(timedelta(hours=-3)))) == AGORA, modulo
        assert modulo._sem_tz(AGORA) == AGORA, modulo
        assert modulo._sem_tz(None) is None, modulo


def test_leituras_com_data_aware_extrema_nao_derrubam():
    # cronometro aberto desde o fim do calendario: decorrido 0
    sessao = SessaoEstudo(owner_id="user:568", status="em_andamento",
                          iniciado_em=MAX_AWARE, pausas_segundos=0)
    out = sessoes_estudo.sessao_out(sessao, AGORA)
    assert out["decorrido_segundos"] == 0, out
    assert out["iniciado_em"] == datetime.max.isoformat() + "Z", out
    # prazo aware extremo nao passa do teto iniciado + duracao
    prova = Simulado(owner_id="user:568", status="em_andamento",
                     iniciado_em=AGORA, prazo_em=MAX_AWARE,
                     duracao_segundos=10800)
    assert simulado.prazo_efetivo(prova) == AGORA + timedelta(hours=3)


if __name__ == "__main__":
    test_sem_tz_extremo_clampa_nos_quatro_servicos()
    test_leituras_com_data_aware_extrema_nao_derrubam()
    print("S-568 OK")
