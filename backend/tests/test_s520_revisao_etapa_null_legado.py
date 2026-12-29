"""S-520: linha legada de revisao_espacada com etapa NULL (coluna
antiga sem NOT NULL) derrubava a fila e o registro de acerto antes
do vencimento com TypeError: o clamp max(0, min(etapa, 3)) nao
cobre None (S-302/S-320 cobriram negativa/gigante, nao NULL), e a
tela Hoje/Revisoes inteira virava 500 por uma linha suja.

Etapa NULL vale 0 (primeiro intervalo, 1 dia), sem apagar a linha
nem mexer em quem tem etapa boa.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s520-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import revisao  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Enunciado sujo?", "Enunciado bom?"):
        q = Question(owner_id="user:520", subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado, option_a="A",
                     option_b="B", option_c="C", option_d="D",
                     option_e="E", correct_option="A",
                     answer_verified=True)
        db.add(q)
        db.commit()
        ids.append(q.id)
    # tabela legada anulavel (como a de producao, criada antes do
    # NOT NULL do modelo)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE revisao_espacada"))
        conn.execute(text(
            "CREATE TABLE revisao_espacada (id INTEGER PRIMARY KEY,"
            " owner_id VARCHAR(120), question_id INTEGER,"
            " etapa INTEGER, vencimento DATETIME,"
            " acertos_seguidos INTEGER, erros INTEGER,"
            " concluida BOOLEAN, criado_em DATETIME,"
            " atualizado_em DATETIME)"))
        conn.execute(text(
            "INSERT INTO revisao_espacada (owner_id, question_id,"
            " etapa, vencimento, acertos_seguidos, erros, concluida)"
            " VALUES ('user:520', :q, NULL, :v, 0, 1, 0)"),
            {"q": ids[0], "v": AGORA + timedelta(days=2)})
        conn.execute(text(
            "INSERT INTO revisao_espacada (owner_id, question_id,"
            " etapa, vencimento, acertos_seguidos, erros, concluida)"
            " VALUES ('user:520', :q, 2, :v, 0, 1, 0)"),
            {"q": ids[1], "v": AGORA + timedelta(days=2)})
    return db, ids


def test_etapa_null_nao_derruba_fila_nem_registro():
    db, (suja, boa) = _db()
    fila = revisao.fila(db, "user:520", AGORA)
    por_id = {q["id"]: q for q in fila["proximas"]}
    assert por_id[suja]["etapa"] == 0, fila
    assert por_id[suja]["intervalo_dias"] == 1, fila
    assert por_id[boa]["etapa"] == 2, fila
    assert por_id[boa]["intervalo_dias"] == 7, fila
    # acerto antes de vencer nao avanca, mas tambem nao derruba
    out = revisao.registrar_resultado(db, "user:520", suja, True, AGORA)
    assert out["etapa"] == 0 and out["intervalo_dias"] == 1, out
    assert out["concluida"] is False, out


if __name__ == "__main__":
    test_etapa_null_nao_derruba_fila_nem_registro()
    print("S-520 OK")
