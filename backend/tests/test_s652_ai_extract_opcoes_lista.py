"""S-652: extracao por IA com "options" em lista ordenada
(["um", "dois", ...], desvio comum do schema em dict) perdia a
questao inteira: _merge so aceitava dict, as alternativas viravam
vazias e, com gabarito de letra, a questao era descartada em
silencio. Lista de textos vale na ordem A..E; item nao-texto vale
vazio (S-205) e gabarito em alternativa vazia segue sem gabarito
(nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import ai_extract  # noqa: E402

_OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": ["Um", "Dois", "Tres", "Quatro", "Cinco"],
    "answer": "B", "explanation": "Comentario da questao.",
}


def _merge(q):
    return ai_extract._merge([{"answer_key": {}, "questions": [q]}])


def test_opcoes_lista_ordenada_aceita():
    out = _merge(_OK)
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"] == {"A": "Um", "B": "Dois", "C": "Tres",
                            "D": "Quatro", "E": "Cinco"}, q
    assert q["correct"] == "B", q


def test_opcoes_lista_item_nao_texto_e_gabarito_vazio():
    out = _merge({**_OK, "options": ["Um", ["Dois"], "Tres"]})
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"]["B"] == "", q
    assert q["correct"] is None, q


if __name__ == "__main__":
    test_opcoes_lista_ordenada_aceita()
    test_opcoes_lista_item_nao_texto_e_gabarito_vazio()
    print("S-652 OK")
