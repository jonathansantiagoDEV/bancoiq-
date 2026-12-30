"""S-698: "Gabarito da organizadora: B" inline (a banca que
organiza o certame; idem "da banca organizadora" e "da comissao
organizadora/examinadora") vazava grudado na alternativa E e a
letra era perdida, embora "da banca examinadora" ja valesse
inline (S-674). Idem "oficial da organizadora" e "Resposta da
organizadora". Anulada sai da E e duplo segue sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s698.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _q(gab):
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\n{gab}")
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]


def test_gabarito_organizadora_inline():
    for gab in ("Gabarito da organizadora: B",
                "Gabarito da banca organizadora: B",
                "Gabarito da comissão organizadora: B",
                "Gabarito da comissão examinadora: B",
                "Gabarito oficial da organizadora: B",
                "Resposta da organizadora: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_organizadora_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito da organizadora: anulada",
                "Gabarito da banca organizadora: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_organizadora_inline()
    test_organizadora_anulada_e_duplo_sem_gabarito()
    print("S-698 OK")
