"""S-004: facetas não carrega o enunciado inteiro de todas as questões.

A contagem por disciplina e a lista de ids só precisam do PREFIXO do
enunciado (disciplina explícita "Nome - ..."). Antes, cada chamada de
/questions/facetas trazia statement completo de todo o acervo duas
vezes (ids + contagem), em Python — peso no banco e na rede a cada
filtro. Agora: uma varredura só, substr(ltrim(statement),1,200) no
SQL, resultado idêntico (inclusive prefixo com espaços à esquerda e
Previdenciário fora no preset dpe-pb).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question
from app.services import metadados


def _db_com_questoes():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    longo = "x" * 5000
    db.add_all([
        # prefixo manda sobre o subject gravado
        Question(owner_id="dono", subject="Direito Administrativo",
                 statement=f"Direito Constitucional - Direitos fundamentais - {longo}"),
        # espaços à esquerda: strip() na leitura já tratava; ltrim no SQL mantém
        Question(owner_id="dono", subject="Direito Administrativo",
                 statement=f"   Direito Constitucional - ADCT - {longo}"),
        Question(owner_id="dono", subject="Direito Administrativo",
                 statement=f"Ato administrativo {longo}"),
        Question(owner_id="dono", subject="Direito Previdenciário",
                 statement=f"Benefício {longo}"),
        Question(owner_id="dono", subject="Português",
                 statement=f"Interpretação {longo}", fonte="inedita"),
        # fora do acervo: não conta
        Question(owner_id="dono", subject="Direito Constitucional",
                 statement="revisão", needs_review=True),
        Question(owner_id="outro", subject="Direito Constitucional",
                 statement="de outro dono"),
    ])
    db.commit()
    return engine, db


def test_facetas_resultado_identico_sem_enunciado_inteiro():
    engine, db = _db_com_questoes()
    sqls = []

    @event.listens_for(engine, "before_cursor_execute")
    def _captura(conn, cursor, statement, params, context, executemany):
        sqls.append(statement.lower())

    r = metadados.facetas(db, ["dono"], {}, preset="dpe-pb")
    # Previdenciário fora no preset; revisão e outro dono fora
    assert r["total"] == 4, r
    disc = {i["valor"]: i["questoes"] for i in r["disciplinas"]}
    assert disc == {"Direito Constitucional": 2,
                    "Direito Administrativo": 1,
                    "Língua Portuguesa": 1}, disc
    assert len(r["ids"]) == 4

    # filtro por disciplina usa a efetiva (prefixo), igual à lista
    r2 = metadados.facetas(db, ["dono"],
                           {"disciplina": "Direito Constitucional"},
                           preset="dpe-pb")
    assert r2["total"] == 2, r2

    # sem preset, Previdenciário conta (dado não apagado)
    r3 = metadados.facetas(db, ["dono"], {}, preset=None)
    assert r3["total"] == 5, r3

    # o peso: nenhuma consulta traz statement cru; o prefixo vem cortado
    selects = [s for s in sqls if s.strip().startswith("select")]
    assert selects
    assert all("substr" in s for s in selects if "statement" in s), selects
    # uma varredura de enunciados só por chamada (antes eram duas)
    com_statement = [s for s in selects if "statement" in s]
    assert len(com_statement) == 3, com_statement  # 1 por chamada x 3


if __name__ == "__main__":
    test_facetas_resultado_identico_sem_enunciado_inteiro()
    print("PASS test_s004_facetas_leves")
