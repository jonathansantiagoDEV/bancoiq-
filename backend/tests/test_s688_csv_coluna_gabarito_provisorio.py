"""S-688: coluna de gabarito do CSV "gabarito_provisorio"/
"resposta_provisoria" nao era reconhecida -- a questao
importava sem gabarito (Curadoria) perdendo a letra que
estava na planilha, embora "gabarito_preliminar"/
"resposta_preliminar" ja valessem (S-651/S-676) e
"provisório" seja o mesmo qualificador. Duplo/anulada na
celula continuam sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(coluna, gab="B"):
    cab = f"enunciado;a;b;c;d;e;{coluna}\n"
    r = parse_questions(_csv_texto(cab + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (coluna, gab, r)
    return r["questions"][0]["correct"]


def test_coluna_gabarito_provisorio():
    for coluna in ("gabarito_provisorio", "resposta_provisoria",
                   "gabarito_oficial_provisorio"):
        assert _correct(coluna) == "B", coluna


def test_coluna_provisoria_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct("gabarito_provisorio", gab) is None, gab


if __name__ == "__main__":
    test_coluna_gabarito_provisorio()
    test_coluna_provisoria_duplo_e_anulada_sem_gabarito()
    print("S-688 OK")
