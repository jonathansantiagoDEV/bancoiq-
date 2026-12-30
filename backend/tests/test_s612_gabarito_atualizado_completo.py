"""S-612: cabeca de gabarito com qualificador "atualizado"/
"completo" ("Gabarito atualizado: B", "Gabarito completo: B",
"Resposta atualizada: B", "Resposta completa: B" -- o gabarito
republicado apos recurso e o gabarito completo do material) nao
era reconhecida: a linha vazava grudada na alternativa E e a
letra era perdida, embora os mesmos qualificadores ja valessem
no nome do arquivo de gabarito (S-603) e "Gabarito oficial:"/
"Gabarito da banca:" ja fossem cabeca (S-361/S-600). Anulada com
a mesma cabeca idem. Mencao no meio do enunciado nao vira
gabarito."""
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


def test_gabarito_atualizado_e_completo():
    for cabeca in ("Gabarito atualizado", "Gabarito completo",
                   "Resposta atualizada", "Resposta completa",
                   "Gabarito oficial atualizado"):
        q = _questao(f"{cabeca}: B")
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca


def test_anulada_atualizado_e_completo_sem_vazar():
    for cabeca in ("Gabarito atualizado", "Gabarito completo",
                   "Resposta atualizada"):
        q = _questao(f"{cabeca}: anulada")
        assert q["correct"] is None, cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca


def test_mencao_no_enunciado_nao_vira_gabarito():
    enunciado = ("O gabarito atualizado sera publicado amanha e o "
                 "completo ja circula. " + _ENUN)
    r = parse_questions(f"1. {enunciado}\n{_OPTS}\nGabarito: B")
    q = r["questions"][0]
    assert q["correct"] == "B"
    assert "gabarito atualizado sera publicado" in q["statement"]


if __name__ == "__main__":
    test_gabarito_atualizado_e_completo()
    test_anulada_atualizado_e_completo_sem_vazar()
    test_mencao_no_enunciado_nao_vira_gabarito()
    print("S-612 OK")
