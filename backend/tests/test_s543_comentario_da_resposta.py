"""S-543: cabeca de comentario "Comentario da resposta:" /
"Justificativa da resposta:" / "Explicacao da resposta:" nao
era reconhecida -- a linha vazava grudada na alternativa E e a
explicacao era perdida, embora "Comentario do gabarito/da
questao/da banca:" (S-446) ja valessem. E o mesmo qualificador
de origem na mesma cabeca."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_comentario_da_resposta_vira_explicacao():
    for cabeca in ("Comentario da resposta",
                   "Justificativa da resposta",
                   "Explicacao da resposta"):
        texto = (f"1. {_ENUN}\n{_OPTS}\nGabarito: B\n"
                 f"{cabeca}: porque a lei preve assim neste caso.")
        q = parse_questions(texto)["questions"][0]
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca
        assert q["explanation"] == \
            "porque a lei preve assim neste caso.", cabeca
