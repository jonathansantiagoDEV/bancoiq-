import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question, SourceFile
from app.services import seed

ITEM = {"id": 1, "disciplina_edital": "Direito Administrativo", "topico": "Atos",
        "enunciado": "Questao do seed sobre atos administrativos validos?",
        "alts": {"A": "um", "B": "dois", "C": "tres", "D": "quatro", "E": "cinco"},
        "gab": "B", "comentario": "ok", "header": ""}

def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Question.__table__, SourceFile.__table__])
    return sessionmaker(bind=engine)()

def test_duplicata_no_arquivo_insere_uma_vez(monkeypatch):
    db = _db()
    monkeypatch.setattr(seed, "_load", lambda: (b"x", [dict(ITEM), dict(ITEM)]))
    seed.ensure_seed(db, "dono")
    assert db.query(Question).count() == 1

def test_preencher_gabarito_limpa_needs_review():
    q = Question(owner_id="dono", statement=ITEM["enunciado"], subject="A classificar",
                 topic="Não classificado", option_a="um", option_b="dois",
                 correct_option=None, answer_verified=False, needs_review=True,
                 review_reasons="gabarito ausente ou inválido no seed")
    assert seed._preencher_vazios(q, dict(ITEM)) is True
    assert q.correct_option == "B" and q.answer_verified is True
    assert q.needs_review is False and q.review_reasons == ""

def test_campo_nao_texto_vale_vazio():
    q = Question(owner_id="dono")
    item = dict(ITEM, disciplina_edital=["Direito"], topico={"x": 1},
                enunciado=["texto"], header=["h"],
                alts={"A": ["um"], "B": "dois"})
    seed._apply_item(q, item)
    assert q.subject == "A classificar" and q.topic == "Não classificado"
    assert q.statement == "" and q.option_a == "" and q.original_subject == ""
