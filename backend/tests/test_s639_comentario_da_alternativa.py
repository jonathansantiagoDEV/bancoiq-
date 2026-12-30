"""S-639: cabeca de comentario "Explicacao da alternativa
correta:"/"Comentario do gabarito oficial:" (material comentado)
vazava grudada na alternativa E e o comentario se perdia, embora
"da resposta" (S-543), "das alternativas" e "do gabarito"/
"oficial" separados ja valessem. Mencao no meio do enunciado nao
vira comentario."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_comentario_da_alternativa_e_do_gabarito_oficial():
    for cabeca in ("Explicação da alternativa correta:",
                   "Justificativa da alternativa:",
                   "Análise da alternativa correta:",
                   "Comentário do gabarito oficial:",
                   "Correção da alternativa correta:"):
        r = parse_questions(
            f"Questão 1. {_ENUN}\n{_OPTS}\nGabarito: B\n"
            f"{cabeca} porque a lei preve assim.")
        q = r["questions"][0]
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca
        assert q["explanation"] == "porque a lei preve assim.", cabeca


def test_mencao_no_enunciado_nao_vira_comentario():
    enunciado = ("Considere a explicacao da alternativa correta "
                 "citada no material de apoio. " + _ENUN)
    q = parse_questions(
        f"Questão 1. {enunciado}\n{_OPTS}\nGabarito: B")["questions"][0]
    assert "explicacao da alternativa correta" in q["statement"]
    assert q["explanation"] == ""


if __name__ == "__main__":
    test_comentario_da_alternativa_e_do_gabarito_oficial()
    test_mencao_no_enunciado_nao_vira_comentario()
    print("S-639 OK")
