import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question, SourceFile
from app.services import metadados

def test_ano_com_underscore_recusado():
    for ano in ("2_023", "2023.0", True):
        try:
            metadados.montar_metadados(ano=ano)
            raise AssertionError(f"ano {ano!r} aceito")
        except ValueError:
            pass
    assert metadados.montar_metadados(ano="2023")["ano"] == 2023
    assert metadados.montar_metadados(ano=2023)["ano"] == 2023

def test_banca_por_extenso_vira_oficial():
    m = metadados.montar_metadados(banca="Fundação Carlos Chagas", prova_oficial=True)
    assert m["fonte"] == "oficial_fcc", m
    m2 = metadados.montar_metadados(banca="Cebraspe", prova_oficial=True)
    assert m2["fonte"] == "oficial", m2

def test_backfill_limpa_banca_caixa_espaco():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Question.__table__, SourceFile.__table__])
    db = sessionmaker(bind=engine)()
    for banca in ("fcc", " FCC ", "FCC"):
        db.add(Question(owner_id="dono", statement="q", fonte="inedita", exam_board=banca))
    db.add(Question(owner_id="dono", statement="q", fonte="oficial_fcc", exam_board="fcc"))
    db.commit()
    metadados.backfill(db, "dono")
    bancas = [q.exam_board for q in db.query(Question).order_by(Question.id)]
    assert bancas == ["", "", "", "fcc"], bancas
