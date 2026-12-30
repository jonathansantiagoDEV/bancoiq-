"""S-713: extracao por IA com a letra no campo
"opcao_correta"/"item_correto" (desvio comum do schema em
"answer", prompt em portugues; "opcao correta"/"item correto"
ja valem como cabeca inline, S-506, e "alternativa_correta"/
"letra_correta" ja valem como campo, S-701) perdia o
gabarito: _merge so lia "answer" e os aliases de S-689/S-701.
"answer" do schema manda sobre o alias, duplo segue sem
gabarito e gabarito em alternativa vazia segue sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s698.db")

from app.services import ai_extract  # noqa: E402

_OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": {"A": "Um", "B": "Dois", "C": "Tres",
                "D": "Quatro", "E": "Cinco"},
    "explanation": "Comentario da questao.",
}


def _merge(q):
    return ai_extract._merge([{"answer_key": {}, "questions": [q]}])


def test_campo_opcao_correta_vale_como_answer():
    for campo in ("opcao_correta", "item_correto"):
        out = _merge({**_OK, campo: "B"})
        assert out["found"] == 1, (campo, out)
        assert out["questions"][0]["correct"] == "B", campo


def test_answer_manda_e_duplo_sem_gabarito():
    out = _merge({**_OK, "answer": "C", "opcao_correta": "B"})
    assert out["questions"][0]["correct"] == "C", out
    out = _merge({**_OK, "opcao_correta": "B ou C"})
    assert out["questions"][0]["correct"] is None, out
    out = _merge({**_OK, "options": {"A": "Um", "B": ["Dois"],
                                     "C": "Tres"},
                  "item_correto": "B"})
    assert out["questions"][0]["correct"] is None, out


if __name__ == "__main__":
    test_campo_opcao_correta_vale_como_answer()
    test_answer_manda_e_duplo_sem_gabarito()
    print("S-713 OK")
