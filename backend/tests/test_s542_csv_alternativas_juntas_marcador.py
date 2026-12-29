"""S-542: alternativas juntas no CSV com marcador "A - x",
"A: x", "A] x" ou "A} x" importavam com o marcador grudado no
texto ("A - um"), embora esses marcadores ja valessem no texto
corrido (OPT_START/normalize, S-456/S-468) e "A) x"/"A. x" ja
valessem na celula juntas. Alem de poluir a alternativa, o
gabarito como texto exato da certa nao casava. Duplo/anulada
na celula continuam sem gabarito (nunca inventar)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import _csv_texto
from app.services.parsing import parse_questions

_ENUN = "Enunciado longo da questao para analise do candidato aqui."


def _questao(juntas, gab="C"):
    csv = ('enunciado;alternativas;gabarito\n'
           f'"{_ENUN}";"{juntas}";{gab}\n')
    r = parse_questions(_csv_texto(csv, ".csv"))
    assert r["found"] == 1, (juntas, gab, r)
    return r["questions"][0]


def test_alternativas_juntas_sem_marcador_grudado():
    for juntas in (
            "A - um | B - dois | C - tres | D - quatro | E - cinco",
            "A: um | B: dois | C: tres | D: quatro | E: cinco",
            "A] um | B] dois | C] tres | D] quatro | E] cinco",
            "A} um | B} dois | C} tres | D} quatro | E} cinco"):
        q = _questao(juntas)
        assert q["correct"] == "C", juntas
        assert q["options"] == {"A": "um", "B": "dois", "C": "tres",
                                "D": "quatro", "E": "cinco"}, juntas


def test_alternativas_juntas_gabarito_texto_e_duplo():
    juntas = "A - um | B - dois | C - tres | D - quatro | E - cinco"
    assert _questao(juntas, "tres")["correct"] == "C"
    for gab in ("C ou D", "anulada", "X"):
        assert _questao(juntas, gab)["correct"] is None, gab
