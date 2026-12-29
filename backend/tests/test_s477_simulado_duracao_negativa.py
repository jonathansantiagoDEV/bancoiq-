"""S-477: duracao_segundos negativa legada vazava como duracao
efetiva negativa do simulado.

duracao_efetiva so aparava o teto (3h30, S-463) e tratava 0/NULL
como padrao via ``or``; negativa passava: resumo mostrava
duracao negativa, prazo_efetivo caia ANTES da largada (prova
nascia expirada/auto-entregue) e entregar gravava tempo usado
negativo. Duracao nao-positiva vale o padrao de 3h, como 0/NULL.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s477.db")

from app.models import Simulado  # noqa: E402
from app.services import simulado as sim  # noqa: E402

INICIO = datetime(2026, 12, 29, 9, 0)


def _sim(duracao):
    return Simulado(owner_id="user:477", status="em_andamento",
                    iniciado_em=INICIO,
                    prazo_em=INICIO + timedelta(hours=3),
                    duracao_segundos=duracao)


def test_duracao_negativa_vale_padrao():
    s = _sim(-3600)
    assert sim.duracao_efetiva(s) == sim.DURACAO_PADRAO
    assert sim.prazo_efetivo(s) == INICIO + timedelta(hours=3)


def test_duracao_valida_e_legado_intactos():
    assert sim.duracao_efetiva(_sim(3600)) == 3600
    assert sim.duracao_efetiva(_sim(0)) == sim.DURACAO_PADRAO
    assert sim.duracao_efetiva(_sim(999999)) == sim.DURACAO_LEGADO_MAX


if __name__ == "__main__":
    test_duracao_negativa_vale_padrao()
    test_duracao_valida_e_legado_intactos()
    print("S-477 OK")
