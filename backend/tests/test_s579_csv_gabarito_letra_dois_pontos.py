"""S-579: celula de gabarito do CSV "Letra: B" (e
"alternativa: B"/"opcao: B"/"letra - B") ficava sem gabarito,
embora "letra B"/"alternativa B" ja valessem na celula e
"Letra: B" ja valesse no texto corrido (S-492). O separador
entre a palavra e a letra e so formatacao. Duplo/anulada na
celula continuam sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_CAB = "enunciado;a;b;c;d;e;gabarito\n"
_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(gab):
    r = parse_questions(_csv_texto(_CAB + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]["correct"]


def test_csv_letra_com_separador_antes_da_letra():
    for gab in ("Letra: B", "alternativa: B", "opção: B",
                "letra - B", "letra: b"):
        assert _correct(gab) == "B", gab


def test_csv_letra_com_separador_duplo_e_anulada_sem_gabarito():
    for gab in ("letra: B ou C", "letra: anulada", "letra: X"):
        assert _correct(gab) is None, gab


if __name__ == "__main__":
    test_csv_letra_com_separador_antes_da_letra()
    test_csv_letra_com_separador_duplo_e_anulada_sem_gabarito()
    print("S-579 OK")
