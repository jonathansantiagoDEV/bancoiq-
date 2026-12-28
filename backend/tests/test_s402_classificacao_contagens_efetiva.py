"""S-402: _contagens da classificacao usava o subject CRU, nao a
disciplina efetiva (prefixo do enunciado) que classificar_questao
ja respeita desde o S-329. Previdenciario pelo prefixo gravado como
Constitucional sem topico contava no total/a_classificar e entrava
como incerta eterna em toda rodada (nunca classificada, nunca
excluida), divergindo das outras telas."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Question
from app.services import classificacao


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()

    def q(subj, topic, stmt):
        x = Question(owner_id="local-dev", subject=subj, topic=topic,
                     statement=stmt, option_a="a", option_b="b",
                     option_c="c", option_d="d", option_e="e",
                     correct_option="A", answer_verified=True,
                     nivel="medio")
        db.add(x)

    q("Direito Constitucional", "",
      "Direito Previdenciário - Benefícios - Segundo a Constituição "
      "Federal, o art. 5º trata de direitos do segurado?")
    q("Direito Constitucional",
      "Direitos e garantias individuais (art. 5º)",
      "Questao constitucional comum sobre direitos individuais "
      "do cidadao brasileiro?")
    db.commit()
    return db


def test_previdenciario_pelo_prefixo_fora_das_contagens():
    db = _db()
    c = classificacao._contagens(db, ["local-dev"])
    assert c["total"] == 1, c
    assert c["excluidas_fora_do_edital"] == 1, c
    assert c["a_classificar"] == 0, c
    assert c["por_disciplina"] == {"Direito Constitucional": 1}, c


def test_executar_nao_lista_previdenciario_como_incerta():
    db = _db()
    r = classificacao.executar(db, aplicar=False)
    assert r["incertas"] == 0, r
    assert r["antes"]["total"] == r["depois"]["total"] == 1, r
