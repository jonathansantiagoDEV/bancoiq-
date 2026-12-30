"""S-677: extracao por IA com "options" em dict cujas chaves
trazem o marcador da alternativa ({"A)": "um", "(B)": "dois",
...}, desvio comum do schema em chaves "A".."E") perdia a
questao inteira: _merge so lia a chave pelada, as alternativas
viravam vazias e, com gabarito de letra, a questao era
descartada em silencio, embora lista (S-652) e lista de objetos
(S-664) ja valessem. Chave com marcador vale pela letra dela;
gabarito em alternativa vazia segue sem gabarito (nunca
inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services import ai_extract  # noqa: E402

_OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": {"A)": "Um", "B)": "Dois", "C)": "Tres",
                "D)": "Quatro", "E)": "Cinco"},
    "answer": "B", "explanation": "Comentario da questao.",
}


def _merge(q):
    return ai_extract._merge([{"answer_key": {}, "questions": [q]}])


def test_opcoes_chave_com_marcador():
    for opts in (_OK["options"],
                 {"(A)": "Um", "(B)": "Dois", "(C)": "Tres"},
                 {"A.": "Um", "B.": "Dois", "C.": "Tres"},
                 {"[A]": "Um", "[B]": "Dois", "[C]": "Tres"},
                 {"a)": "Um", "b)": "Dois", "c)": "Tres"}):
        out = _merge({**_OK, "options": opts})
        assert out["found"] == 1, (opts, out)
        q = out["questions"][0]
        assert q["options"]["A"] == "Um", (opts, q)
        assert q["options"]["B"] == "Dois", (opts, q)
        assert q["correct"] == "B", (opts, q)


def test_chave_marcador_gabarito_vazio_sem_gabarito():
    out = _merge({**_OK, "options": {"A)": "Um", "B)": ["Dois"],
                                     "C)": "Tres"}})
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"]["B"] == "", q
    assert q["correct"] is None, q


if __name__ == "__main__":
    test_opcoes_chave_com_marcador()
    test_chave_marcador_gabarito_vazio_sem_gabarito()
    print("S-677 OK")
