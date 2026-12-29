"""S-523: tentativa legada com elapsed_seconds fora de tipo
(texto "NaN"/"abc" de coluna antiga sem tipo forte) derrubava a
tela Hoje inteira: os minutos da semana somavam o campo cru com
min/max (TypeError com texto; NaN float contaminava a soma e o
round() estourava). Uma tentativa suja = nenhum Hoje.

Texto numerico vale como numero (padrao S-509/S-510); lixo vale
0 na soma de minutos, sem apagar a tentativa nem mexer nas boas.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s523-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Attempt, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def test_hoje_elapsed_legado_nao_derruba_nem_infla():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id="user:523", subject="Direito Constitucional",
                 topic="Art. 5", statement="Enunciado?", option_a="A",
                 option_b="B", option_c="C", option_d="D",
                 option_e="E", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    # boa 120s + numerica em texto 180s + duas sujas (valem 0)
    for elapsed in (120, 180, 60, 30):
        db.add(Attempt(owner_id="user:523", question_id=q.id,
                       selected_option="A", is_correct=True,
                       elapsed_seconds=elapsed,
                       created_at=AGORA - timedelta(hours=1)))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE attempts SET elapsed_seconds = '180'"
            " WHERE elapsed_seconds = 180"))
        conn.execute(text(
            "UPDATE attempts SET elapsed_seconds = 'NaN'"
            " WHERE elapsed_seconds = 60"))
        conn.execute(text(
            "UPDATE attempts SET elapsed_seconds = 'abc'"
            " WHERE elapsed_seconds = 30"))
    db.expire_all()
    out = cockpit.hoje(db, "user:523", agora=AGORA)
    assert out["indicadores"]["minutos_semana"] == 5, out["indicadores"]
    assert out["indicadores"]["tentativas"] == 4, out["indicadores"]


if __name__ == "__main__":
    test_hoje_elapsed_legado_nao_derruba_nem_infla()
    print("S-523 OK")
