"""S-689: extracao por IA com a letra no campo "gabarito"
(desvio comum do schema em "answer", prompt em portugues)
perdia o gabarito: _merge so lia "answer" e a questao
importava sem letra (Curadoria) mesmo com a letra no JSON,
embora lista (S-652), lista de objetos (S-664) e chave com
marcador (S-677) ja valessem. Idem "resposta"/
"resposta_correta"/"correct_answer". "answer" do schema
manda sobre o alias, duplo segue sem gabarito e gabarito em
alternativa vazia segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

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


def test_campo_gabarito_vale_como_answer():
    for campo in ("gabarito", "resposta", "resposta_correta",
                  "correct_answer"):
        out = _merge({**_OK, campo: "B"})
        assert out["found"] == 1, (campo, out)
        assert out["questions"][0]["correct"] == "B", campo


def test_answer_manda_e_duplo_sem_gabarito():
    out = _merge({**_OK, "answer": "C", "gabarito": "B"})
    assert out["questions"][0]["correct"] == "C", out
    out = _merge({**_OK, "gabarito": "B ou C"})
    assert out["questions"][0]["correct"] is None, out
    out = _merge({**_OK, "options": {"A": "Um", "B": ["Dois"],
                                     "C": "Tres"},
                  "gabarito": "B"})
    assert out["questions"][0]["correct"] is None, out


if __name__ == "__main__":
    test_campo_gabarito_vale_como_answer()
    test_answer_manda_e_duplo_sem_gabarito()
    print("S-689 OK")
