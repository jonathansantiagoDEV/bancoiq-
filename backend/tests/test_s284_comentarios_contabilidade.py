import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question
from app.services import comentarios_oficiais as co

def test_item_sem_comentario_conta():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Question.__table__])
    db = sessionmaker(bind=engine)()
    antigo = co._cache
    co._cache = [{"comentario": ""}, {"comentario": "  "}, {"enunciado": "x"}]
    try:
        r = co.aplicar(db, "dono")
    finally:
        co._cache = antigo
    assert r["catalogo"] == 3
    assert r["atualizadas"] + r["ja_comentadas"] + r["sem_casamento"] == 3, r
