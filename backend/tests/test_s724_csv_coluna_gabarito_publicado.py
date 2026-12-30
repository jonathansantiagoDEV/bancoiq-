"""S-724: coluna de gabarito do CSV "gabarito_publicado"/
"resposta_publicada" nao era reconhecida -- a questao
importava sem gabarito (Curadoria) perdendo a letra que
estava na planilha, embora "gabarito_divulgado" ja valesse
(S-712). Duplo/anulada na celula continuam sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(coluna, gab="B"):
    cab = f"enunciado;a;b;c;d;e;{coluna}\n"
    r = parse_questions(_csv_texto(cab + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (coluna, gab, r)
    return r["questions"][0]["correct"]


def test_coluna_gabarito_publicado():
    for coluna in ("gabarito_publicado",
                   "resposta_publicada",
                   "gabarito_oficial_publicado"):
        assert _correct(coluna) == "B", coluna


def test_coluna_publicado_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct("gabarito_publicado", gab) is None, gab


if __name__ == "__main__":
    test_coluna_gabarito_publicado()
    test_coluna_publicado_duplo_e_anulada_sem_gabarito()
    print("S-724 OK")
