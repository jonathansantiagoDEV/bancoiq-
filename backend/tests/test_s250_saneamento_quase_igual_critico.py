"""S-250 GRAVE: saneamento "quase iguais" apagava questao distinta.

Similaridade >= 0,90 do enunciado + >= 0,80 das alternativas + mesmo
gabarito fundia questoes longas que diferem so pela negacao ("pode
dispensar" x "nao pode dispensar") ou so pelo numero ("30 dias" x
"60 dias"): sanear(aplicar=True) removia uma questao real e transferia
o historico para a errada.

Regra: quase-igual so funde se os tokens criticos (negacao/excecao e
numeros do enunciado+alternativas) forem os mesmos dos dois lados.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Question  # noqa: E402
from app.services import saneamento  # noqa: E402

DONO = "aluno:teste"
BASE = (
    "Considerando o regime juridico aplicavel aos servidores publicos "
    "civis da Uniao, das autarquias e das fundacoes publicas federais, "
    "e tendo em vista as disposicoes constitucionais e legais sobre a "
    "materia, a autoridade competente {trecho} a exigencia de concurso "
    "publico para o provimento do cargo efetivo em questao, observadas "
    "as hipoteses expressamente previstas na legislacao vigente e os "
    "principios da administracao publica. Assinale a alternativa correta."
)
OPTS = dict(option_a="alternativa um do enunciado", option_b="alternativa dois",
            option_c="alternativa tres", option_d="alternativa quatro",
            option_e="alternativa cinco")


def _db(pares):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    for trecho in pares:
        db.add(Question(owner_id=DONO, subject="Direito Administrativo",
                        topic="Servidores", nivel="medio",
                        statement=BASE.format(trecho=trecho),
                        correct_option="A", answer_verified=True, **OPTS))
    db.commit()
    return db


def test_negacao_e_numero_nao_fundem():
    db = _db(["pode dispensar", "nao pode dispensar"])
    r = saneamento.sanear(db, DONO, aplicar=True)
    assert db.query(Question).filter_by(owner_id=DONO).count() == 2, r
    db2 = _db(["deve decidir em 30 dias sobre dispensar",
               "deve decidir em 60 dias sobre dispensar"])
    r2 = saneamento.sanear(db2, DONO, aplicar=True)
    assert db2.query(Question).filter_by(owner_id=DONO).count() == 2, r2


def test_quase_igual_de_verdade_continua_fundindo():
    db = _db(["pode dispensar", "pode dispensar"])
    saneamento.sanear(db, DONO, aplicar=True)
    assert db.query(Question).filter_by(owner_id=DONO).count() == 1


if __name__ == "__main__":
    test_negacao_e_numero_nao_fundem()
    test_quase_igual_de_verdade_continua_fundindo()
    print("s250 ok")
