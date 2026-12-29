"""S-519: coluna de gabarito do CSV com qualificador
("gabarito_oficial", "gabarito_definitivo", "alternativa_correta",
"letra_correta") nao era reconhecida -- a questao importava sem
gabarito (Curadoria) perdendo a letra que estava na planilha,
embora "gabarito"/"resposta_correta" ja valessem e o qualificador
ja valesse no texto ("Gabarito oficial: B"). Duplo/anulada na
celula continuam sem gabarito (nunca inventar)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import _csv_texto
from app.services.parsing import parse_questions

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(coluna, gab="B"):
    cab = f"enunciado;a;b;c;d;e;{coluna}\n"
    r = parse_questions(_csv_texto(cab + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (coluna, gab, r)
    return r["questions"][0]["correct"]


def test_coluna_gabarito_qualificada():
    for coluna in ("gabarito_oficial", "gabarito_definitivo",
                   "alternativa_correta", "letra_correta"):
        assert _correct(coluna) == "B", coluna


def test_coluna_qualificada_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct("gabarito_oficial", gab) is None, gab
