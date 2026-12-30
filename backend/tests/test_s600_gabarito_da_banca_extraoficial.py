"""S-600: cabeca de gabarito com qualificador "da banca"/
"extraoficial" ("Gabarito da banca: B", "Gabarito oficial da
banca: B", "Resposta extraoficial: B" -- o gabarito que a banca
publica e o extraoficial dos cursinhos) nao era reconhecida: a
linha vazava grudada na alternativa E e a letra era perdida,
embora "Gabarito oficial:"/"Comentario da banca:" ja valessem
(S-361/S-446). Anulada com a mesma cabeca idem. Mencao no meio
do enunciado nao vira gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return parse_questions(f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_gabarito_da_banca_e_extraoficial():
    for cabeca in ("Gabarito da banca", "Resposta da banca",
                   "Gabarito oficial da banca",
                   "Gabarito extraoficial", "Resposta extraoficial"):
        q = _questao(f"{cabeca}: B")
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca


def test_anulada_da_banca_e_extraoficial_sem_vazar():
    for cabeca in ("Gabarito da banca", "Gabarito extraoficial"):
        q = _questao(f"{cabeca}: anulada")
        assert q["correct"] is None, cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca


def test_mencao_no_enunciado_nao_vira_gabarito():
    enunciado = ("O gabarito da banca sera publicado amanha e o "
                 "extraoficial ja circula. " + _ENUN)
    r = parse_questions(f"1. {enunciado}\n{_OPTS}\nGabarito: B")
    q = r["questions"][0]
    assert q["correct"] == "B"
    assert "gabarito da banca sera publicado" in q["statement"]


if __name__ == "__main__":
    test_gabarito_da_banca_e_extraoficial()
    test_anulada_da_banca_e_extraoficial_sem_vazar()
    test_mencao_no_enunciado_nao_vira_gabarito()
    print("S-600 OK")
