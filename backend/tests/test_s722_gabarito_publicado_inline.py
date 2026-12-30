"""S-722: "Gabarito publicado: B" inline (idem "publicado pela
banca", "oficial publicado" e "Resposta publicada") vazava
grudado na alternativa E e a letra era perdida, embora o
sinonimo "divulgado" ja valesse inline (S-710). Anulada sai
da E e duplo segue sem gabarito (nunca inventar)."""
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


def test_gabarito_publicado_inline():
    for gab in ("Gabarito publicado: B",
                "Gabarito publicado pela banca: B",
                "Gabarito oficial publicado: B",
                "Resposta publicada: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_publicado_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito publicado: anulada",
                "Gabarito publicado pela banca: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_publicado_inline()
    test_publicado_anulada_e_duplo_sem_gabarito()
    print("S-722 OK")
