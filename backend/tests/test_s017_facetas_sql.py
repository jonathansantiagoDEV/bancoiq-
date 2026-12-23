"""S-017 degrau 1: facetas sem canonicalizar linha a linha.

Perfil da contagem (5000 questoes, local): o custo era norm()
(unicodedata+regex) repetido por linha em disciplina_canonica +
fora_do_edital_dpe, para os mesmos subjects milhares de vezes.
CASE no SQL e passada unica em Python foram medidos e ficaram mais
lentos (2-4x e ~1,3x) — reprovados por medicao. Degrau 1, sem tocar
em dado: candidato de prefixo por dicionario (trecho antes do
primeiro separador), canonicalizacao/fora cacheados por
(subject, candidato) na chamada e prefixo cortado em 48 no SQL
(nome mais longo 45 + separador). Equivalencia exigida com o
comportamento anterior (S-004/S-006/S-008), inclusive travessao,
espacos/tab a esquerda, minuscula (NAO casa), nome sem " - "
(NAO casa), nome mais longo do edital e apelido de subject.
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
        # prefixo manda sobre subject (hifen)
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="ADCT", fonte="oficial_fcc", year=2024,
                 exam_board="FCC", nivel="medio",
                 statement="Direito Constitucional - ADCT - texto"),
        # travessao longo + espacos/tab a esquerda: prefixo manda
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", fonte="inedita", nivel="medio",
                 statement=" \t\nDireito Administrativo \u2014 Atos - texto"),
        # minuscula NAO e prefixo explicito: vale o subject
        Question(owner_id="dono", subject="Direitos Humanos",
                 topic="Tratados", fonte="inedita", nivel="medio",
                 statement="direito constitucional - texto"),
        # nome sem " - " NAO e prefixo: vale o subject (apelido)
        Question(owner_id="dono", subject="Português",
                 topic="Crase", fonte="material_john", nivel="medio",
                 statement="Língua Portuguesa: assinale a correta"),
        # nome mais longo do edital como prefixo
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Gestão", fonte="inedita", nivel="superior",
                 statement="Administração Pública Aplicada às "
                           "Defensorias - Gestão - texto"),
        # fora do edital sem acento no prefixo (S-008)
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Benefícios", fonte="oficial_fcc", year=2023,
                 exam_board="FCC", nivel="medio",
                 statement="Direito Previdenciario - Benefícios - texto"),
        # subject desconhecido fica como esta (qualquer concurso)
        Question(owner_id="dono", subject="Matemática",
                 topic="Porcentagem", fonte="inedita", nivel="medio",
                 statement="Calcule 10% de 200"),
        # excluidas: revisao pendente, arquivada, outro dono
        Question(owner_id="dono", subject="Direito Constitucional",
                 topic="X", statement="texto", needs_review=True),
        Question(owner_id="dono", subject="Direito Constitucional",
                 topic="X", statement="texto", arquivada=True),
        Question(owner_id="outro", subject="Direito Constitucional",
                 topic="X", statement="texto"),
    ])
    db.commit()
    return db


def _mapa(itens):
    return {str(i["valor"]): i["questoes"] for i in itens}


def test_equivalencia_preset_dpe():
    db = _db()
    r = metadados.facetas(db, ["dono"], {}, preset="dpe-pb")
    # fora: previdenciario efetivo; total 6 de 7 do dono ativas
    assert r["total"] == 6, r
    assert _mapa(r["disciplinas"]) == {
        "Direito Constitucional": 1,
        "Direito Administrativo": 1,
        "Direitos Humanos": 1,
        "Língua Portuguesa": 1,
        "Administração Pública Aplicada às Defensorias": 1,
        "Matemática": 1,
    }, r["disciplinas"]
    assert sum(_mapa(r["assuntos"]).values()) == 6, r["assuntos"]
    assert _mapa(r["fontes"])["oficial_fcc"] == 1, r["fontes"]


def test_equivalencia_filtro_disciplina_e_outro_filtro():
    db = _db()
    r = metadados.facetas(db, ["dono"],
                          {"disciplina": "Direito Administrativo",
                           "fonte": "inedita"}, preset="dpe-pb")
    assert r["total"] == 1, r
    # contagem por disciplina ignora a propria dimensao, reflete fonte
    assert _mapa(r["disciplinas"]) == {
        "Direito Administrativo": 1,
        "Direitos Humanos": 1,
        "Administração Pública Aplicada às Defensorias": 1,
        "Matemática": 1,
    }, r["disciplinas"]
    # fonte ignora a si mesma, reflete a disciplina efetiva
    fontes = _mapa(r["fontes"])
    assert fontes["inedita"] == 1 and fontes["oficial_fcc"] == 0, fontes


def test_sem_preset_nada_corta():
    db = _db()
    r = metadados.facetas(db, ["dono"], {}, preset=None)
    assert r["total"] == 7, r
    assert _mapa(r["disciplinas"])["Direito Previdenciário"] == 1


def test_norm_cacheado_por_subject():
    from app.services import curadoria
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add_all([
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", fonte="inedita", nivel="medio",
                 statement=f"Questao numero {i} sobre atos")
        for i in range(300)
    ])
    db.commit()
    chamadas = {"n": 0}
    norm_original = curadoria.norm

    def _conta(valor=None):
        chamadas["n"] += 1
        return norm_original(valor)

    curadoria.norm = _conta
    try:
        r = metadados.facetas(db, ["dono"],
                              {"disciplina": "Direito Administrativo",
                               "fonte": "inedita"}, preset="dpe-pb")
    finally:
        curadoria.norm = norm_original
    assert r["total"] == 300, r["total"]
    # antes: ~4 norm por linha (canonica + fora, 2 varreduras) = >1000
    assert chamadas["n"] < 60, chamadas


if __name__ == "__main__":
    test_equivalencia_preset_dpe()
    test_equivalencia_filtro_disciplina_e_outro_filtro()
    test_sem_preset_nada_corta()
    test_norm_cacheado_por_subject()
    print("PASS test_s017_facetas_sql")
