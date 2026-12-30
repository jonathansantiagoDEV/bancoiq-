"""S-577: alternativas juntas no CSV separadas so por espaco
("A) um B) dois C) tres...", "(A) um (B) dois...") descartavam
a linha inteira (0 questoes), embora o mesmo formato valha no
texto corrido (duas por linha, S-256) e as juntas com "|"/";"
ja valessem (S-363/S-542). So sequencia A..E em ordem a partir
do inicio da celula corta: marcador fora de ordem continua
sendo texto da alternativa, sem inventar corte."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Enunciado longo da questao para analise do candidato aqui."


def _questao(juntas, gab="C"):
    csv = ('enunciado;alternativas;gabarito\n'
           f'"{_ENUN}";"{juntas}";{gab}\n')
    r = parse_questions(_csv_texto(csv, ".csv"))
    assert r["found"] == 1, (juntas, gab, r)
    return r["questions"][0]


def test_juntas_separadas_so_por_espaco():
    for juntas in (
            "A) um B) dois C) tres D) quatro E) cinco",
            "(A) um (B) dois (C) tres (D) quatro (E) cinco",
            "A. um B. dois C. tres D. quatro E. cinco"):
        q = _questao(juntas)
        assert q["correct"] == "C", juntas
        assert q["options"] == {"A": "um", "B": "dois", "C": "tres",
                                "D": "quatro", "E": "cinco"}, juntas


def test_juntas_espaco_gabarito_texto_e_duplo():
    juntas = "A) um B) dois C) tres D) quatro E) cinco"
    assert _questao(juntas, "tres")["correct"] == "C"
    for gab in ("C ou D", "anulada", "X"):
        assert _questao(juntas, gab)["correct"] is None, gab


if __name__ == "__main__":
    test_juntas_separadas_so_por_espaco()
    test_juntas_espaco_gabarito_texto_e_duplo()
    print("S-577 OK")
