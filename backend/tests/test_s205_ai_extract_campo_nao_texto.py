"""S-205 varredura 2026-12-24: extracao IA com campo nao-texto.

_merge convertia qualquer campo com str(): enunciado/alternativa em
lista e materia/explicacao em dict viravam "['...']"/"{...}" como
texto da questao importada, e gabarito em lista (["B"], na questao ou
no answer_key) casava a letra dentro do repr e virava gabarito de
verdade. Campo nao-texto vale vazio, como em S-196/S-202/S-204;
numero inteiro continua aceito (schema da IA as vezes manda int).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import ai_extract  # noqa: E402

OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": {"A": "Um", "B": "Dois", "C": "Tres", "D": "Quatro", "E": "Cinco"},
    "answer": "B", "explanation": "Comentario da questao.",
}


def _merge(q, key=None):
    return ai_extract._merge([{"answer_key": key or {}, "questions": [q]}])


def test_valida_continua_aceita_numero_int_tambem():
    out = _merge({**OK, "number": 7})
    assert out["found"] == 1
    assert out["questions"][0]["correct"] == "B"
    assert out["questions"][0]["number"] == 7


def test_enunciado_e_alternativa_nao_texto_nao_viram_repr():
    assert _merge({**OK, "statement": ["Assinale a correta sobre direitos."]})["found"] == 0
    opts = dict(OK["options"])
    opts["B"] = ["Dois"]
    out = _merge({**OK, "options": opts})
    # alternativa B vazia: gabarito B nao pode ser aceito
    assert out["questions"][0]["options"]["B"] == ""
    assert out["questions"][0]["correct"] is None


def test_gabarito_nao_texto_nao_inventa():
    assert _merge({**OK, "answer": ["B"]})["questions"][0]["correct"] is None
    q = {**OK, "answer": None}
    assert _merge(q, {"1": ["B"]})["questions"][0]["correct"] is None


def test_materia_e_explicacao_nao_texto_valem_vazio():
    out = _merge({**OK, "subject": {"nome": "Constitucional"},
                  "explanation": ["Comentario."]})
    q = out["questions"][0]
    assert q["subject"] == "Não classificada"
    assert q["explanation"] == ""
    assert out["with_explanation"] == 0


if __name__ == "__main__":
    test_valida_continua_aceita_numero_int_tambem()
    test_enunciado_e_alternativa_nao_texto_nao_viram_repr()
    test_gabarito_nao_texto_nao_inventa()
    test_materia_e_explicacao_nao_texto_valem_vazio()
