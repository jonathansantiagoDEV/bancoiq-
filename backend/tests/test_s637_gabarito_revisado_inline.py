"""S-637: "Gabarito revisado/retificado/corrigido: B" inline
(gabarito republicado apos revisao) vazava grudado na alternativa
E e a letra era perdida, embora o mesmo qualificador ja valesse
no nome do arquivo (S-627) e "atualizado/completo" ja valesse
inline (S-612). Idem "Resposta revisada: B" e a forma anulada.
Duplo segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _q(gab):
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\n{gab}")
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]


def test_gabarito_revisado_retificado_corrigido_inline():
    for gab in ("Gabarito revisado: B", "Gabarito retificado: B",
                "Gabarito corrigido: B", "Gabarito oficial revisado: B",
                "Resposta revisada: B", "Resposta retificada: B",
                "Resposta corrigida: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_gabarito_revisado_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito revisado: anulada",
                "Gabarito revisado: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_revisado_retificado_corrigido_inline()
    test_gabarito_revisado_anulada_e_duplo_sem_gabarito()
    print("S-637 OK")
