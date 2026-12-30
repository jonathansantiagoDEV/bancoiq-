"""S-676: coluna de gabarito do CSV com os qualificadores que o
texto e o nome de arquivo ja aceitam mas a planilha nao
("gabarito_comentado", "gabarito_revisado", "resposta_final",
"gabarito_da_banca"...) nao era reconhecida -- a questao
importava sem gabarito (Curadoria) perdendo a letra que estava
na planilha, embora os qualificadores de S-651/S-663 ja
valessem. Duplo/anulada na celula continuam sem gabarito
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


def test_coluna_gabarito_qualificador_restante2():
    for coluna in ("gabarito_comentado", "gabarito_atualizado",
                   "gabarito_completo", "gabarito_revisado",
                   "gabarito_retificado", "gabarito_corrigido",
                   "gabarito_extraoficial", "gabarito_da_banca",
                   "gabarito_da_banca_examinadora",
                   "resposta_comentada", "resposta_atualizada",
                   "resposta_completa", "resposta_revisada",
                   "resposta_final", "resposta_preliminar",
                   "resposta_extraoficial", "resposta_da_banca"):
        assert _correct(coluna) == "B", coluna


def test_coluna_qualificada_duplo_e_anulada_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct("gabarito_comentado", gab) is None, gab


if __name__ == "__main__":
    test_coluna_gabarito_qualificador_restante2()
    test_coluna_qualificada_duplo_e_anulada_sem_gabarito()
    print("S-676 OK")
