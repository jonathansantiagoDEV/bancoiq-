"""S-006: com filtro de disciplina, as outras facetas usam a efetiva.

A lista e o total de /questions/facetas filtram pela disciplina
efetiva (prefixo explícito do enunciado manda sobre o subject
gravado), mas assunto/fonte/ano/banca/órgão/cargo/nível ainda
filtravam pelo subject no SQL. Resultado: filtro Constitucional
total=2, assuntos somando 1, fontes somando 1 e anos/bancas vazios
(a oficial FCC com prefixo Constitucional sumia dos contadores).
Agora os ids da disciplina efetiva são calculados uma vez (prefixo
cortado no SQL) e aplicados nas contagens das outras dimensões.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question
from app.services import metadados


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add_all([
        # efetiva Constitucional pelo prefixo; subject gravado é outro
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Direitos fundamentais",
                 statement="Direito Constitucional - Direitos "
                           "fundamentais - texto",
                 fonte="oficial_fcc", year=2023, exam_board="FCC",
                 orgao="DPE", cargo="Técnico", nivel="medio"),
        Question(owner_id="dono", subject="Direito Constitucional",
                 topic="ADCT", statement="Texto sobre ADCT",
                 fonte="inedita", nivel="medio"),
        # fora do filtro: Administrativo de verdade
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", statement="Ato administrativo",
                 fonte="oficial_fcc", year=2023, exam_board="FCC"),
        # fora do acervo
        Question(owner_id="outro", subject="Direito Constitucional",
                 topic="ADCT", statement="de outro dono",
                 fonte="inedita"),
    ])
    db.commit()
    return db


def _mapa(itens):
    return {str(i["valor"]): i["questoes"] for i in itens}


def test_outras_facetas_pela_disciplina_efetiva():
    db = _db()
    r = metadados.facetas(
        db, ["dono"], {"disciplina": "Direito Constitucional"},
        preset="dpe-pb")
    assert r["total"] == 2, r
    # assuntos somam o total do filtro, incluindo o do prefixo
    assert _mapa(r["assuntos"]) == {"Direitos fundamentais": 1,
                                     "ADCT": 1}, r["assuntos"]
    fontes = _mapa(r["fontes"])
    assert fontes["oficial_fcc"] == 1 and fontes["inedita"] == 1, fontes
    assert r["por_fonte"]["oficial_fcc"] == 1, r["por_fonte"]
    assert r["oficiais_sem_ano"] == 0, r
    assert _mapa(r["anos"]) == {"2023": 1}, r["anos"]
    assert _mapa(r["bancas"]) == {"FCC": 1}, r["bancas"]
    assert _mapa(r["orgaos"]) == {"DPE": 1}, r["orgaos"]
    assert _mapa(r["cargos"]) == {"Técnico": 1}, r["cargos"]
    assert _mapa(r["niveis"])["medio"] == 2, r["niveis"]
    # contagem por disciplina segue refletindo os outros filtros
    disc = _mapa(r["disciplinas"])
    assert disc["Direito Constitucional"] == 2, disc
    assert disc["Direito Administrativo"] == 1, disc


def test_disciplina_com_outro_filtro():
    # disciplina + fonte: cada dimensão ignora a si mesma, mas a
    # disciplina continua valendo pela efetiva em todas
    db = _db()
    r = metadados.facetas(
        db, ["dono"],
        {"disciplina": "Direito Constitucional",
         "fonte": "oficial_fcc"},
        preset="dpe-pb")
    assert r["total"] == 1, r
    assert _mapa(r["assuntos"]) == {"Direitos fundamentais": 1}, \
        r["assuntos"]
    fontes = _mapa(r["fontes"])
    assert fontes["oficial_fcc"] == 1 and fontes["inedita"] == 1, fontes
    assert _mapa(r["anos"]) == {"2023": 1}, r["anos"]


def test_sem_filtro_disciplina_nada_muda():
    db = _db()
    r = metadados.facetas(db, ["dono"], {}, preset="dpe-pb")
    assert r["total"] == 3, r
    assert sum(i["questoes"] for i in r["assuntos"]) == 3, r["assuntos"]
    assert r["por_fonte"]["oficial_fcc"] == 2, r["por_fonte"]


if __name__ == "__main__":
    test_outras_facetas_pela_disciplina_efetiva()
    test_disciplina_com_outro_filtro()
    test_sem_filtro_disciplina_nada_muda()
    print("PASS test_s006_facetas_disciplina_efetiva")
