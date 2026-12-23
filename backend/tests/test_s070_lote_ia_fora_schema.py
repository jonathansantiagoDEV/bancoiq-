"""Lote S-070/S-071/S-072: IA fora do schema nao derruba o fluxo.

A IA as vezes devolve JSON valido com conteiner errado (lista onde
era objeto, string onde era lista). Antes isso virava AttributeError
cru e perdia a importacao/geracao inteira, inclusive a questao
legitima do mesmo lote. Correcao: ignorar o trecho invalido, nunca
inventar gabarito.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import ai_extract, questoes_geradas  # noqa: E402

QUESTAO_OK = {
    "number": "1", "subject": "Direito Constitucional",
    "statement": "Assinale a alternativa correta sobre direitos fundamentais.",
    "options": {"A": "Um", "B": "Dois", "C": "Tres", "D": "Quatro", "E": "Cinco"},
    "answer": "B", "explanation": "",
}


# S-070: ai_extract
def test_s070_loads_nao_dict_vira_vazio():
    assert ai_extract._loads("[1,2]") == {}
    assert ai_extract._loads('"texto"') == {}
    assert ai_extract._loads('{"questions": []}') == {"questions": []}


def test_s070_merge_ignora_trecho_invalido_e_mantem_legitima():
    parts = [
        "lixo",
        {"answer_key": ["1-B"], "questions": {"1": QUESTAO_OK}},
        {"answer_key": {"2": "C"}, "questions": [
            "questao solta",
            {**QUESTAO_OK, "options": ["Um", "Dois"]},
            QUESTAO_OK,
        ]},
    ]
    out = ai_extract._merge(parts)
    assert out["found"] == 1
    assert out["questions"][0]["correct"] == "B"


def test_s070_merge_sem_gabarito_nao_inventa():
    q = {**QUESTAO_OK, "answer": None}
    out = ai_extract._merge([{"answer_key": "1-B", "questions": [q]}])
    assert out["questions"][0]["correct"] is None


# S-071: questoes_geradas._validar
def _questao_gerada_ok():
    return {
        "statement": "Segundo o art. 5o, assinale a correta sobre direitos.",
        "options": {"A": "Alternativa um detalhada", "B": "Alternativa dois detalhada",
                    "C": "Alternativa tres detalhada", "D": "Alternativa quatro detalhada",
                    "E": "Alternativa cinco detalhada"},
        "answer": "A", "artigo": "art. 5o",
        "explanation": "O art. 5o garante o direito descrito no enunciado.",
    }


def test_s071_validar_ignora_invalida_e_mantem_legitima():
    questions, seen = [], set()
    raw = ["lixo", {**_questao_gerada_ok(), "options": ["A", "B"]},
           _questao_gerada_ok()]
    questoes_geradas._validar(raw, questions, seen, 5)
    assert len(questions) == 1
    assert questions[0]["answer"] == "A"


def test_s071_validar_raw_nao_lista():
    questions, seen = [], set()
    questoes_geradas._validar({"questions": []}, questions, seen, 5)
    questoes_geradas._validar("texto", questions, seen, 5)
    assert questions == []


# S-072: questoes_geradas._conferir
def test_s072_conferir_respostas_nao_lista_nao_alinha(monkeypatch=None):
    candidatas = [{"statement": "Q1", "options": {L: L for L in "ABCDE"},
                   "answer": "A"},
                  {"statement": "Q2", "options": {L: L for L in "ABCDE"},
                   "answer": "B"}]
    original = ai_extract.call_with_system
    try:
        for respostas in ("AB", {"1": "A", "2": "B"}, 42):
            ai_extract.call_with_system = (
                lambda *a, _r=respostas, **k: {"respostas": _r})
            assert questoes_geradas._conferir("trecho", candidatas) == [], respostas
        ai_extract.call_with_system = lambda *a, **k: {"respostas": ["A", "X"]}
        out = questoes_geradas._conferir("trecho", candidatas)
        assert len(out) == 1 and out[0]["answer"] == "A"
    finally:
        ai_extract.call_with_system = original
