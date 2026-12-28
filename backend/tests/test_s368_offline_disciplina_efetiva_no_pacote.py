"""S-368: o pacote offline filtrava pela disciplina
efetiva (S-009), mas entregava subject/topic CRUS gravados. Questão de
Constitucional pelo prefixo, gravada como Previdenciário, entrava no
pacote DPE-PB rotulada "Direito Previdenciário" — no aparelho ela
aparecia fora do edital e não casava o filtro de Constitucional."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, Question
from app.services import offline


def _db():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id="dono", subject="Direito Previdenciário",
                 topic="Benefícios", correct_option="A", nivel="medio",
                 option_a="certa", option_b="errada",
                 statement="Direito Constitucional - Direitos "
                           "fundamentais - questao do edital")
    db.add(q); db.commit()
    return db, q.id


def test_pacote_rotula_disciplina_efetiva():
    db, qid = _db()
    pacote = offline.montar_pacote(db, "dono", preset="dpe-pb")
    assert [q["id"] for q in pacote["questoes"]] == [qid], pacote
    item = pacote["questoes"][0]
    assert item["subject"] == "Direito Constitucional", item
    assert item["topic"] == "Direitos fundamentais", item


if __name__ == "__main__":
    test_pacote_rotula_disciplina_efetiva()
    print("OK")
