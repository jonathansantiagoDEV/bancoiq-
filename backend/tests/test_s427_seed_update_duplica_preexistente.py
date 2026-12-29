"""S-427: versao nova do seed duplicava questao pre-existente.

Na primeira aplicacao, item identico (enunciado+alternativas) a
questao que o dono ja tinha nao era inserido — mas tambem nao era
vinculado ao marcador. Na troca de versao, a busca so olhava
questoes do marcador: nao achava a pre-existente e inseria a
copia, dobrando a questao no acervo do dono.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, SourceFile  # noqa: E402
from app.services import seed  # noqa: E402

ITEM = {"id": 1, "disciplina_edital": "Direito Administrativo",
        "topico": "Atos",
        "enunciado": "Questao do seed sobre atos administrativos validos?",
        "alts": {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
                 "E": "cinco"},
        "gab": "B", "comentario": "ok", "header": ""}


def test_update_nao_duplica_questao_que_ja_existia(monkeypatch):
    e = create_engine("sqlite://")
    Base.metadata.create_all(
        e, tables=[Question.__table__, SourceFile.__table__])
    db = sessionmaker(bind=e)()
    # dono ja tinha a questao (importacao propria, sem marcador)
    db.add(Question(owner_id="dono", subject="Direito Administrativo",
                    topic="Atos", statement=ITEM["enunciado"],
                    option_a="um", option_b="dois", option_c="tres",
                    option_d="quatro", option_e="cinco",
                    correct_option="B", answer_verified=True))
    db.commit()
    monkeypatch.setattr(seed, "_load", lambda: (b"v1", [dict(ITEM)]))
    r = seed.ensure_seed(db, "dono")
    assert r["inserted"] == 0 and db.query(Question).count() == 1, r
    # versao nova do arquivo (SHA muda), mesmo item
    monkeypatch.setattr(seed, "_load", lambda: (b"v2", [dict(ITEM)]))
    r = seed.ensure_seed(db, "dono")
    assert r["inserted"] == 0, r
    assert db.query(Question).count() == 1


if __name__ == "__main__":
    print("rode via run_all (fixture monkeypatch)")
