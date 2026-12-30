"""S-700: coluna de gabarito do CSV "gabarito_da_organizadora"/
"resposta_da_organizadora" (idem "da_banca_organizadora"/
"da_comissao_organizadora") nao era reconhecida -- a questao
importava sem gabarito (Curadoria) perdendo a letra que estava
na planilha, embora "gabarito_da_banca_examinadora" ja valesse
(S-676). Duplo/anulada na celula continuam sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s700.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(coluna, gab="B"):
    cab = f"enunciado;a;b;c;d;e;{coluna}\n"
    r = parse_questions(_csv_texto(cab + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (coluna, gab, r)
    return r["questions"][0]["correct"]


def test_coluna_gabarito_organizadora():
    for coluna in ("gabarito_da_organizadora",
                   "gabarito_da_banca_organizadora",
                   "gabarito_da_comissao_organizadora",
                   "gabarito_da_comissao_examinadora",
                   "resposta_da_organizadora",
                   "resposta_da_comissao_organizadora"):
        assert _correct(coluna) == "B", coluna


def test_coluna_organizadora_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct("gabarito_da_organizadora", gab) is None, gab


if __name__ == "__main__":
    test_coluna_gabarito_organizadora()
    test_coluna_organizadora_duplo_e_anulada_sem_gabarito()
    print("S-700 OK")
