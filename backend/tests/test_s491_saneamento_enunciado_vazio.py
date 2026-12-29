"""S-491: questoes com enunciado vazio (legadas/com problema)
formavam um grupo de "duplicatas" entre si — chave identica
vazia — e o saneamento apagava todas menos uma, sem texto nao
da para afirmar que sao a mesma questao (padrao do dedupe do
simulado/offline/pipeline). Enunciado sem texto nao deduplica;
duplicata de verdade, com enunciado, continua agrupando.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.models import Question  # noqa: E402
from app.services import saneamento  # noqa: E402


def _q(qid, statement, gab=None):
    return Question(id=qid, owner_id="user:t", statement=statement,
                    option_a="", option_b="", option_c="",
                    option_d="", option_e="", correct_option=gab,
                    explanation="")


def test_enunciado_vazio_nao_agrupa():
    qs = [_q(1, ""), _q(2, "   "), _q(3, None), _q(4, "?!")]
    assert saneamento._grupos_duplicadas(qs) == []


def test_duplicata_com_enunciado_segue_agrupando():
    texto = "Assinale a alternativa correta sobre o prazo legal vigente."
    grupos = saneamento._grupos_duplicadas([_q(1, texto), _q(2, texto)])
    assert [[q.id for q in g] for g in grupos] == [[1, 2]], grupos


if __name__ == "__main__":
    test_enunciado_vazio_nao_agrupa()
    test_duplicata_com_enunciado_segue_agrupando()
    print("S-491 OK")
