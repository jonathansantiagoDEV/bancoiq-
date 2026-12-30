"""S-664: extracao por IA com "options" em lista de objetos
([{"letter": "A", "text": "um"}, ...], desvio comum do schema
em dict) perdia a questao inteira: a lista so aceitava textos
(S-652), os objetos viravam vazios e, com gabarito de letra, a
questao era descartada em silencio. Objeto vale pelo campo de
texto e, havendo letra, pela letra (lista fora de ordem nao
embaralha as alternativas); item sem texto vale vazio e
gabarito em alternativa vazia segue sem gabarito (nunca
inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-teste.db")

from app.services import ai_extract  # noqa: E402

_OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": [
        {"letter": "B", "text": "Dois"},
        {"letter": "A", "text": "Um"},
        {"letter": "C", "text": "Tres"},
        {"letter": "D", "text": "Quatro"},
        {"letter": "E", "text": "Cinco"},
    ],
    "answer": "B", "explanation": "Comentario da questao.",
}


def _merge(q):
    return ai_extract._merge([{"answer_key": {}, "questions": [q]}])


def test_opcoes_lista_objetos_pela_letra():
    out = _merge(_OK)
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"] == {"A": "Um", "B": "Dois", "C": "Tres",
                            "D": "Quatro", "E": "Cinco"}, q
    assert q["correct"] == "B", q


def test_opcoes_objetos_sem_letra_e_dict_de_objetos():
    out = _merge({**_OK, "options": [{"texto": "Um"}, {"texto": "Dois"},
                                     {"texto": "Tres"}]})
    assert out["found"] == 1, out
    assert out["questions"][0]["options"]["B"] == "Dois", out
    out = _merge({**_OK, "options": {"A": {"text": "Um"},
                                     "B": {"text": "Dois"},
                                     "C": {"text": "Tres"}}})
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"]["B"] == "Dois" and q["correct"] == "B", q


def test_objeto_sem_texto_e_gabarito_vazio():
    out = _merge({**_OK, "options": [
        {"letter": "A", "text": "Um"},
        {"letter": "B", "text": ["Dois"]},
        {"letter": "C", "text": "Tres"}]})
    assert out["found"] == 1, out
    q = out["questions"][0]
    assert q["options"]["B"] == "", q
    assert q["correct"] is None, q


if __name__ == "__main__":
    test_opcoes_lista_objetos_pela_letra()
    test_opcoes_objetos_sem_letra_e_dict_de_objetos()
    test_objeto_sem_texto_e_gabarito_vazio()
    print("S-664 OK")
