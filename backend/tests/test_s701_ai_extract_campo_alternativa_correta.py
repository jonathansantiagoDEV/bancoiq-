"""S-701: extracao por IA com a letra no campo
"alternativa_correta"/"letra_correta" (desvio comum do schema
em "answer", prompt em portugues; os mesmos nomes ja valem
como coluna do CSV, S-519) perdia o gabarito: _merge so lia
"answer" e os aliases de S-689. Idem "correct_option"/
"correct_letter". "answer" do schema manda sobre o alias,
duplo segue sem gabarito e gabarito em alternativa vazia
segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s701.db")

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


def test_campo_alternativa_correta_vale_como_answer():
    for campo in ("alternativa_correta", "letra_correta",
                  "correct_option", "correct_letter"):
        out = _merge({**_OK, campo: "B"})
        assert out["found"] == 1, (campo, out)
        assert out["questions"][0]["correct"] == "B", campo


def test_answer_manda_e_duplo_sem_gabarito():
    out = _merge({**_OK, "answer": "C", "alternativa_correta": "B"})
    assert out["questions"][0]["correct"] == "C", out
    out = _merge({**_OK, "alternativa_correta": "B ou C"})
    assert out["questions"][0]["correct"] is None, out
    out = _merge({**_OK, "options": {"A": "Um", "B": ["Dois"],
                                     "C": "Tres"},
                  "letra_correta": "B"})
    assert out["questions"][0]["correct"] is None, out


if __name__ == "__main__":
    test_campo_alternativa_correta_vale_como_answer()
    test_answer_manda_e_duplo_sem_gabarito()
    print("S-701 OK")
