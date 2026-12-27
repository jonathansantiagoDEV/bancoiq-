"""S-309 GRAVE: busca e indice_busca filtravam/rotulavam pelo subject
cru, nao pela disciplina EFETIVA (prefixo explicito) — padrao S-009
de fila/estatisticas/pacote.

Questao subject="Direito Constitucional" com enunciado
"Direito Previdenciario - Beneficios - ..." vazava na experiencia
DPE-PB rotulada Constitucional; a inversa (subject Previdenciario,
enunciado "Direito Constitucional - Direitos Fundamentais - ...")
sumia da busca/indice no preset.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question
from app.services import cockpit

DONO = "aluno:s309"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = [
        # efetiva fora do edital pelo prefixo; subject dentro
        Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Benefícios", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Direito Previdenciário - Benefícios - "
                           "questao contaminada marcador309"),
        # efetiva dentro pelo prefixo; subject fora
        Question(owner_id=DONO, subject="Direito Previdenciário",
                 topic="Benefícios", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Direito Constitucional - Direitos "
                           "Fundamentais - questao do edital marcador309"),
        Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Direitos Fundamentais", correct_option="A",
                 nivel="medio", option_a="certa", option_b="errada",
                 statement="Questao comum marcador309 sobre direitos"),
    ]
    db.add_all(qs)
    db.commit()
    return db, [q.id for q in qs]


def test_busca_dpe_usa_efetiva():
    db, ids = _db()
    r = cockpit.busca(db, DONO, "marcador309", preset="dpe-pb")
    por_id = {q["id"]: q for q in r["questoes"]}
    assert ids[0] not in por_id, "previdenciario pelo prefixo vazou na busca DPE"
    assert ids[1] in por_id, "constitucional pelo prefixo sumiu da busca DPE"
    assert ids[2] in por_id
    assert por_id[ids[1]]["disciplina"] == "Direito Constitucional", por_id
    assert por_id[ids[1]]["topico"] == "Direitos Fundamentais", por_id
    print("test_busca_dpe_usa_efetiva OK")


def test_busca_match_e_rotulo_pela_efetiva_sem_preset():
    db, ids = _db()
    # match nao pode vir do subject cru contaminado
    r = cockpit.busca(db, DONO, "constitucional")
    achados = {q["id"] for q in r["questoes"]}
    assert ids[0] not in achados, "casou pelo subject cru, nao pelo prefixo"
    assert ids[1] in achados and ids[2] in achados
    # sem preset nada corta, mas o rotulo devolvido e o efetivo
    r = cockpit.busca(db, DONO, "previdenciario")
    por_id = {q["id"]: q for q in r["questoes"]}
    assert ids[0] in por_id, por_id
    assert por_id[ids[0]]["disciplina"] == "Direito Previdenciário", por_id
    assert por_id[ids[0]]["topico"] == "Benefícios", por_id
    print("test_busca_match_e_rotulo_pela_efetiva_sem_preset OK")


def test_indice_busca_dpe_usa_efetiva():
    db, ids = _db()
    cockpit._INDICE_CACHE.clear()
    indice = cockpit.indice_busca(db, DONO, preset="dpe-pb")
    por_id = {q["id"]: q for q in indice["questoes"]}
    assert ids[0] not in por_id, "previdenciario pelo prefixo no indice DPE"
    assert ids[1] in por_id, "constitucional pelo prefixo fora do indice"
    assert ids[2] in por_id
    assert por_id[ids[1]]["disciplina"] == "Direito Constitucional", por_id
    assert por_id[ids[1]]["topico"] == "Direitos Fundamentais", por_id
    # sem preset: entra, rotulada pela efetiva
    cockpit._INDICE_CACHE.clear()
    indice = cockpit.indice_busca(db, DONO)
    por_id = {q["id"]: q for q in indice["questoes"]}
    assert por_id[ids[0]]["disciplina"] == "Direito Previdenciário", por_id
    assert por_id[ids[0]]["topico"] == "Benefícios", por_id
    print("test_indice_busca_dpe_usa_efetiva OK")


if __name__ == "__main__":
    test_busca_dpe_usa_efetiva()
    test_busca_match_e_rotulo_pela_efetiva_sem_preset()
    test_indice_busca_dpe_usa_efetiva()
