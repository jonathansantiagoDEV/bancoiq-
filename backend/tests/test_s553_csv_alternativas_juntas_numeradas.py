"""S-553: alternativas juntas no CSV numeradas ("1) um 2) dois
3) tres 4) quatro 5) cinco" numa celula so) importavam ZERO
questoes -- a linha era descartada por ter menos de 2 opcoes,
embora alternativas numeradas ja valessem em colunas separadas
(S-531), com letra na celula juntas (S-542) e no texto corrido
(S-382). Gabarito duplo/anulada continua sem gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s553.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Enunciado longo da questao para analise do candidato aqui."


def _questao(juntas, gab="C"):
    csv = ('enunciado;alternativas;gabarito\n'
           f'"{_ENUN}";"{juntas}";{gab}\n')
    r = parse_questions(_csv_texto(csv, ".csv"))
    assert r["found"] == 1, (juntas, gab, r)
    return r["questions"][0]


def test_alternativas_juntas_numeradas_viram_a_e():
    for juntas in (
            "1) um 2) dois 3) tres 4) quatro 5) cinco",
            "1. um | 2. dois | 3. tres | 4. quatro | 5. cinco",
            "(1) um (2) dois (3) tres (4) quatro (5) cinco",
            "1) um; 2) dois; 3) tres; 4) quatro; 5) cinco"):
        q = _questao(juntas)
        assert q["correct"] == "C", juntas
        assert q["options"] == {"A": "um", "B": "dois", "C": "tres",
                                "D": "quatro", "E": "cinco"}, juntas


def test_alternativas_juntas_numeradas_gabarito_texto_e_duplo():
    juntas = "1) um 2) dois 3) tres 4) quatro 5) cinco"
    assert _questao(juntas, "tres")["correct"] == "C"
    for gab in ("C ou D", "anulada", "X"):
        assert _questao(juntas, gab)["correct"] is None, gab


if __name__ == "__main__":
    test_alternativas_juntas_numeradas_viram_a_e()
    test_alternativas_juntas_numeradas_gabarito_texto_e_duplo()
    print("S-553 OK")
