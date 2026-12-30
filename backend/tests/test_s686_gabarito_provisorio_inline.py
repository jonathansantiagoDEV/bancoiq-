"""S-686: "Gabarito provisório: B" inline (forma comum de banca
ao divulgar o gabarito antes dos recursos, sinonimo do
"preliminar" ja aceito) vazava grudado na alternativa E e a
letra era perdida. Idem "oficial provisório" e "Resposta
provisória". Anulada sai da E e duplo segue sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _q(gab):
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\n{gab}")
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]


def test_gabarito_provisorio_inline():
    for gab in ("Gabarito provisório: B",
                "Gabarito oficial provisório: B",
                "Resposta provisória: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_provisorio_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito provisório: anulada",
                "Gabarito provisório: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_provisorio_inline()
    test_provisorio_anulada_e_duplo_sem_gabarito()
    print("S-686 OK")
