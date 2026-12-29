"""S-559: horasDia legado como inteiro gigante no concurso_json
(ex.: 10**400, JSON aceita) derrubava o Hoje com OverflowError:
float(bruto) estoura antes das guardas de finito/faixa, e o
except so cobria TypeError/ValueError. S-066/S-217/S-391 cobriram
invalido/bool/caixa — o inteiro gigante ficou.

Gigante vale ausente (sem meta inventada), com fallback para o
alias "horasdia" valido, como o lixo de texto (S-391).
"""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s559-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, User  # noqa: E402
from app.services import cockpit as cock  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
GIGANTE = 10 ** 400


def test_horas_dia_gigante_vale_ausente():
    assert cock._horas_dia_num({"horasDia": GIGANTE}) is None
    assert cock._horas_dia_num({"horasDia": -GIGANTE}) is None
    assert cock._horas_dia_bruto({"horasDia": GIGANTE}) is None
    # alias valido continua valendo quando o canonico e lixo
    assert cock._horas_dia_num(
        {"horasDia": GIGANTE, "horasdia": 3}) == 3.0
    # legitimo inalterado
    assert cock._horas_dia_num({"horasDia": 3}) == 3.0
    assert cock._horas_dia_num({"horasDia": "2,5"}) == 2.5


def test_hoje_com_horas_dia_gigante_nao_derruba():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    u = User(email="s559@example.com", password_hash="x",
             concurso_json=json.dumps(
                 {"nome": "Concurso X", "horasDia": GIGANTE}))
    db.add(u)
    db.commit()
    hoje = cock.hoje(db, f"user:{u.id}", AGORA)
    json.dumps(hoje, allow_nan=False)
    assert hoje["meta_minutos"] is None, hoje


if __name__ == "__main__":
    test_horas_dia_gigante_vale_ausente()
    test_hoje_com_horas_dia_gigante_nao_derruba()
    print("S-559 OK")
