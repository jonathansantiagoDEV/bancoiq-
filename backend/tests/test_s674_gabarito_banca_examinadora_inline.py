"""S-674: "Gabarito da banca examinadora: B" inline (forma comum
de banca/material comentado) vazava grudado na alternativa E e a
letra era perdida, embora "da banca" ja valesse inline (S-600).
Idem "oficial da banca examinadora", "Resposta da banca
examinadora" e a cabeca da secao de comentarios. Anulada sai da E
e duplo segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _q(gab):
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\n{gab}")
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]


def test_gabarito_banca_examinadora_inline():
    for gab in ("Gabarito da banca examinadora: B",
                "Gabarito oficial da banca examinadora: B",
                "Resposta da banca examinadora: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_banca_examinadora_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito da banca examinadora: anulada",
                "Gabarito da banca examinadora: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_banca_examinadora_inline()
    test_banca_examinadora_anulada_e_duplo_sem_gabarito()
    print("S-674 OK")
