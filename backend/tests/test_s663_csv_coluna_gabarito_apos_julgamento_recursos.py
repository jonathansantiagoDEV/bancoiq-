"""S-663: coluna de gabarito do CSV com o qualificador que o
texto e o nome de arquivo ja aceitam mas a planilha nao
("gabarito_apos_julgamento_dos_recursos",
"gabarito_apos_os_recursos",
"resposta_apos_julgamento_dos_recursos") nao era reconhecida
-- a questao importava sem gabarito (Curadoria) perdendo a
letra que estava na planilha, embora "gabarito_apos_recursos"
ja valesse (S-651). Duplo/anulada na celula continuam sem
gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-teste.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(coluna, gab="B"):
    cab = f"enunciado;a;b;c;d;e;{coluna}\n"
    r = parse_questions(_csv_texto(cab + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (coluna, gab, r)
    return r["questions"][0]["correct"]


def test_coluna_gabarito_apos_julgamento_recursos():
    for coluna in ("gabarito_apos_julgamento_dos_recursos",
                   "gabarito_apos_os_recursos",
                   "gabarito_pos_julgamento_dos_recursos",
                   "resposta_apos_julgamento_dos_recursos"):
        assert _correct(coluna) == "B", coluna


def test_coluna_qualificada_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct(
            "gabarito_apos_julgamento_dos_recursos", gab) is None, gab


if __name__ == "__main__":
    test_coluna_gabarito_apos_julgamento_recursos()
    test_coluna_qualificada_duplo_e_anulada_sem_gabarito()
    print("S-663 OK")
