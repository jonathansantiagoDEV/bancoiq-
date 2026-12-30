"""S-725: extracao por IA com a letra no campo
"resposta_certa"/"alternativa_certa" (desvio comum do schema
em "answer", prompt em portugues; "resposta certa"/
"alternativa certa" ja valem como cabeca inline, S-361, e
"resposta_correta"/"alternativa_correta" ja valem como campo,
S-689/S-701) perdia o gabarito: _merge so lia "answer" e os
aliases anteriores. "answer" do schema manda sobre o alias,
duplo segue sem gabarito e gabarito em alternativa vazia
segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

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


def test_campo_resposta_certa_vale_como_answer():
    for campo in ("resposta_certa", "alternativa_certa"):
        out = _merge({**_OK, campo: "B"})
        assert out["found"] == 1, (campo, out)
        assert out["questions"][0]["correct"] == "B", campo


def test_answer_manda_e_duplo_sem_gabarito():
    out = _merge({**_OK, "answer": "C", "resposta_certa": "B"})
    assert out["questions"][0]["correct"] == "C", out
    out = _merge({**_OK, "resposta_certa": "B ou C"})
    assert out["questions"][0]["correct"] is None, out
    out = _merge({**_OK, "options": {"A": "Um", "B": ["Dois"],
                                     "C": "Tres"},
                  "alternativa_certa": "B"})
    assert out["questions"][0]["correct"] is None, out


if __name__ == "__main__":
    test_campo_resposta_certa_vale_como_answer()
    test_answer_manda_e_duplo_sem_gabarito()
    print("S-725 OK")
