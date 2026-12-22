"""S-008: sem filtro de disciplina, o corte fora-do-edital das outras
facetas usa a disciplina EFETIVA (residual do S-006).

No preset dpe-pb, total e contagem por disciplina ja excluem quem a
efetiva (prefixo do enunciado) manda para fora do edital, mas
assunto/fonte/ano/banca/orgao/cargo/nivel so excluiam o subject
gravado "Direito Previdenciario". Questao com subject Administrativo
e prefixo Previdenciario somava nas outras facetas sem estar no
total; a inversa (subject Previdenciario, prefixo Constitucional)
estava no total e sumia das outras facetas.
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
        # efetiva fora do edital pelo prefixo; subject dentro
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Beneficios",
                 statement="Direito Previdenciário - Benefícios - texto",
                 fonte="oficial_fcc", year=2023, exam_board="FCC",
                 orgao="INSS", cargo="Técnico", nivel="medio"),
        # efetiva dentro do edital pelo prefixo; subject fora
        Question(owner_id="dono", subject="Direito Previdenciário",
                 topic="ADCT",
                 statement="Direito Constitucional - ADCT - texto",
                 fonte="oficial_fcc", year=2024, exam_board="FCC",
                 orgao="DPE", cargo="Técnico", nivel="medio"),
        # dentro do edital nos dois
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", statement="Ato administrativo",
                 fonte="inedita", nivel="medio"),
    ])
    db.commit()
    return db


def _mapa(itens):
    return {str(i["valor"]): i["questoes"] for i in itens}


def test_sem_filtro_disciplina_corte_pela_efetiva():
    db = _db()
    r = metadados.facetas(db, ["dono"], {}, preset="dpe-pb")
    assert r["total"] == 2, r
    assert _mapa(r["assuntos"]) == {"ADCT": 1, "Atos": 1}, r["assuntos"]
    fontes = _mapa(r["fontes"])
    assert fontes["oficial_fcc"] == 1 and fontes["inedita"] == 1, fontes
    assert r["por_fonte"]["oficial_fcc"] == 1, r["por_fonte"]
    assert _mapa(r["anos"]) == {"2024": 1}, r["anos"]
    assert _mapa(r["orgaos"]) == {"DPE": 1}, r["orgaos"]
    assert _mapa(r["niveis"])["medio"] == 2, r["niveis"]


def test_corte_efetiva_com_outro_filtro():
    # fonte ativa: a dimensao fonte ignora a si mesma, mas o corte
    # fora-do-edital pela efetiva vale em todas
    db = _db()
    r = metadados.facetas(db, ["dono"], {"fonte": "oficial_fcc"},
                          preset="dpe-pb")
    assert r["total"] == 1, r
    assert _mapa(r["assuntos"]) == {"ADCT": 1}, r["assuntos"]
    fontes = _mapa(r["fontes"])
    assert fontes["oficial_fcc"] == 1 and fontes["inedita"] == 1, fontes
    assert _mapa(r["anos"]) == {"2024": 1}, r["anos"]


def test_sem_preset_nada_corta():
    db = _db()
    r = metadados.facetas(db, ["dono"], {}, preset=None)
    assert r["total"] == 3, r
    assert sum(i["questoes"] for i in r["assuntos"]) == 3, r["assuntos"]


if __name__ == "__main__":
    test_sem_filtro_disciplina_corte_pela_efetiva()
    test_corte_efetiva_com_outro_filtro()
    test_sem_preset_nada_corta()
    print("PASS test_s008_facetas_fora_edital_efetiva")
