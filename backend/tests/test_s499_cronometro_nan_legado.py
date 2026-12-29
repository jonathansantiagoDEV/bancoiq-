"""S-499: estado_json legado do cronometro com NaN/Infinity
(mesma classe do S-496, outro endpoint) derrubava o GET
/cronometro: json.loads aceita as constantes e a resposta saia
com NaN/Infinity crus — JSON invalido para o navegador, que
recusava o corpo inteiro e nunca retomava o cronometro.

Leitura sanea so a constante suja (vira null), sem apagar a
linha nem os campos bons.
"""
import json
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s499-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, CronometroEstado  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add(CronometroEstado(
        owner_id="user:7",
        estado_json='{"v": 1, "restante": NaN, "meta": Infinity,'
                    ' "disciplina": "Portugues"}',
        atualizado_em_ms=1000))
    db.commit()
    return db


def test_cronometro_nan_legado_nao_derruba_leitura():
    out = main.cronometro_ler(user=SimpleNamespace(id=7), db=_db())
    json.dumps(out, allow_nan=False)
    assert out["estado"] == {"v": 1, "restante": None, "meta": None,
                             "disciplina": "Portugues"}, out
    assert out["atualizadoEm"] == 1000, out


if __name__ == "__main__":
    test_cronometro_nan_legado_nao_derruba_leitura()
    print("S-499 OK")
