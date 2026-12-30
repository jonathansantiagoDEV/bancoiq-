"""S-710: "Gabarito divulgado: B" inline (idem "divulgado pela
banca", "oficial divulgado" e "Resposta divulgada") vazava
grudado na alternativa E e a letra era perdida, embora os
demais qualificadores ("oficial", "provisorio"...) ja valessem
inline. Anulada sai da E e duplo segue sem gabarito (nunca
inventar)."""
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


def test_gabarito_divulgado_inline():
    for gab in ("Gabarito divulgado: B",
                "Gabarito divulgado pela banca: B",
                "Gabarito oficial divulgado: B",
                "Resposta divulgada: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_divulgado_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito divulgado: anulada",
                "Gabarito divulgado pela banca: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_divulgado_inline()
    test_divulgado_anulada_e_duplo_sem_gabarito()
    print("S-710 OK")
