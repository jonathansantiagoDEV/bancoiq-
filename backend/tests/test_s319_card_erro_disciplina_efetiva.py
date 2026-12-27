"""S-319: card de erro rotulava disciplina/topico pelo subject cru
(disciplina_canonica), sem a disciplina efetiva do prefixo
explicito (classe S-309): questao "Direito Previdenciario - ..."
gravada como Constitucional virava card de Constitucional.
Correcao: corrigir_disciplina(subject, topic, statement), como
busca/detalhe ja fazem.
"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, ItemRevisao, Question
from app.services import cockpit

AGORA = datetime(2026, 12, 27, 12, 0, 0)
DONO = "aluno:s319"


def test_card_erro_usa_disciplina_efetiva_do_prefixo():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(
        owner_id=DONO, subject="Direito Constitucional",
        topic="Direitos Fundamentais", nivel="medio",
        correct_option="A", option_a="certa", option_b="b",
        statement=("Direito Previdenciário - Benefícios - "
                   "Acerca do beneficio, assinale a correta."))
    db.add(q)
    db.flush()
    cockpit.registrar_erro(db, DONO, q, agora=AGORA)
    db.commit()
    item = db.query(ItemRevisao).one()
    assert item.disciplina == "Direito Previdenciário", item.disciplina
    assert item.topico == "Benefícios", item.topico


def test_card_erro_sem_prefixo_mantem_canonica():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(
        owner_id=DONO, subject="Português", topic="Crase", nivel="medio",
        correct_option="A", option_a="certa", option_b="b",
        statement="Assinale a alternativa correta quanto a crase.")
    db.add(q)
    db.flush()
    cockpit.registrar_erro(db, DONO, q, agora=AGORA)
    db.commit()
    item = db.query(ItemRevisao).one()
    assert item.disciplina == "Língua Portuguesa", item.disciplina
    assert item.topico == "Crase", item.topico
