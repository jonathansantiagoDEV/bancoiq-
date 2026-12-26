import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, Question
from app.services import metadados
def test_prefixo_previdenciario_caixa_e_espaco_fora():
    e=create_engine("sqlite://"); Base.metadata.create_all(e)
    db=sessionmaker(bind=e)()
    for st in ["Direito Previdenci\u00e1rio - Beneficios - texto",
               "direito previdenci\u00e1rio - Beneficios - texto",
               "Direito Previdenci\u00e1rio  - Beneficios - texto",
               "DIREITO PREVIDENCIARIO - Beneficios - texto"]:
        db.add(Question(owner_id="dono",subject="Direito Administrativo",
                        topic="Beneficios",statement=st,fonte="inedita",nivel="medio"))
    db.add(Question(owner_id="dono",subject="Direito Constitucional",
                    topic="ADCT",statement="constitucional - ADCT - texto",
                    fonte="inedita",nivel="medio"))
    db.commit()
    r=metadados.facetas(db,["dono"],{},preset="dpe-pb")
    assert r["total"]==1, r
    assert {i["valor"]:i["questoes"] for i in r["disciplinas"]}=={"Direito Constitucional":1}, r["disciplinas"]
