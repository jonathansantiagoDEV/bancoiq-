"""S-009: revisao, estatisticas por assunto e pacote offline usam a
disciplina EFETIVA (prefixo explicito), nao o subject gravado.

Mesma classe do S-006/S-008: questao gravada como Administrativo com
prefixo "Direito Previdenciario -" aparecia na fila de revisao e no
pacote offline da experiencia DPE-PB e contava como Administrativo
nas estatisticas; a inversa (subject Previdenciario, prefixo
Constitucional) sumia da fila/pacote e das estatisticas.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, Question, RevisaoEspacada
from app.services import offline, revisao

AGORA = datetime(2026, 12, 22, 12, 0, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = [
        # efetiva fora do edital pelo prefixo; subject dentro
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Direito Previdenciário - Benefícios - "
                           "questao contaminada fora do edital"),
        # efetiva dentro pelo prefixo; subject fora
        Question(owner_id="dono", subject="Direito Previdenciário",
                 topic="Benefícios", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Direito Constitucional - Direitos "
                           "fundamentais - questao do edital"),
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Questao comum de administrativo"),
    ]
    db.add_all(qs)
    db.flush()
    for q in qs:
        db.add(RevisaoEspacada(owner_id="dono", question_id=q.id, etapa=0,
                               vencimento=AGORA - timedelta(days=1),
                               erros=1, concluida=False))
        db.add(Attempt(owner_id="dono", question_id=q.id,
                       selected_option="B", is_correct=False,
                       created_at=AGORA - timedelta(days=2)))
    db.commit()
    return db, [q.id for q in qs]


def test_fila_dpe_usa_efetiva():
    db, ids = _db()
    fila = revisao.fila(db, "dono", agora=AGORA, preset="dpe-pb")
    na_fila = {q["id"] for q in fila["questoes"]}
    assert ids[0] not in na_fila, "previdenciario pelo prefixo na fila DPE"
    assert ids[1] in na_fila, "constitucional pelo prefixo sumiu da fila"
    assert ids[2] in na_fila
    subj = {q["id"]: q["subject"] for q in fila["questoes"]}
    assert subj[ids[1]] == "Direito Constitucional", subj
    print("test_fila_dpe_usa_efetiva OK")


def test_estatisticas_dpe_usa_efetiva():
    db, ids = _db()
    est = revisao.estatisticas_assuntos(db, "dono", preset="dpe-pb")
    por_disc = {d["subject"]: d["attempts"] for d in est["by_subject"]}
    assert por_disc.get("Direito Constitucional") == 1, por_disc
    assert por_disc.get("Direito Administrativo") == 1, por_disc
    assert "Direito Previdenciário" not in por_disc, por_disc
    # total geral nao zera (decisao do dono registrada no codigo)
    assert est["attempts"] == 3, est["attempts"]
    print("test_estatisticas_dpe_usa_efetiva OK")


def test_offline_dpe_usa_efetiva():
    db, ids = _db()
    pacote = offline.montar_pacote(db, "dono", preset="dpe-pb")
    no_pacote = {q["id"] for q in pacote["questoes"]}
    assert ids[0] not in no_pacote, "previdenciario pelo prefixo no pacote"
    assert ids[1] in no_pacote, "constitucional pelo prefixo fora do pacote"
    assert ids[2] in no_pacote
    # filtro por disciplina tambem pela efetiva
    pacote_const = offline.montar_pacote(
        db, "dono", disciplina="Direito Constitucional", preset="dpe-pb")
    assert {q["id"] for q in pacote_const["questoes"]} == {ids[1]}
    print("test_offline_dpe_usa_efetiva OK")


def test_sem_preset_nada_corta():
    db, ids = _db()
    fila = revisao.fila(db, "dono", agora=AGORA)
    assert {q["id"] for q in fila["questoes"]} == set(ids)
    pacote = offline.montar_pacote(db, "dono")
    assert {q["id"] for q in pacote["questoes"]} == set(ids)
    print("test_sem_preset_nada_corta OK")


if __name__ == "__main__":
    test_fila_dpe_usa_efetiva()
    test_estatisticas_dpe_usa_efetiva()
    test_offline_dpe_usa_efetiva()
    test_sem_preset_nada_corta()
