"""S-241: _better era lexicografico (with_answer, found):
IA com 1 questao com gabarito substituia 10 do leitor
automatico sem aviso e a importacao perdia o arquivo.
Agora IA com mais gabaritos mas menos questoes e completada
com as do leitor que ela nao leu (sem gabarito, p/ Curadoria),
com aviso; e modo always nao substitui perdendo questao."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import pipeline  # noqa: E402


def _q(n, correct=None):
    return {"number": n, "subject": "X", "topic": "Y",
            "statement": f"Enunciado da questao numero {n} sobre o tema",
            "options": {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"},
            "correct": correct, "explanation": "", "legal_basis": ""}


def _res(qs):
    return {"questions": qs, "found": len(qs),
            "with_answer": sum(1 for q in qs if q["correct"]),
            "with_explanation": 0}


def _rodar(heur, ai, mode="auto"):
    pipeline.parse_questions = lambda text: heur
    pipeline.pdf_layout.looks_like_layout_pdf = lambda p: False
    pipeline.settings.ai_mode = mode
    pipeline.ai_extract.available = lambda: True
    pipeline.ai_extract.provider = lambda: "gemini"
    pipeline.ai_extract.extract_from_text = lambda text: ai
    return pipeline.extract_questions("texto com gabarito: A", None, ".txt")


def test_ia_1_com_gabarito_nao_apaga_10_do_leitor():
    heur = _res([_q(i) for i in range(1, 11)])
    ai = _res([_q(1, correct="A")])
    res, metodo, aviso = _rodar(heur, ai)
    assert res["found"] == 10, res
    assert res["with_answer"] == 1, res
    assert aviso and "9" in aviso, aviso


def test_ia_completa_com_gabarito_vence_sem_aviso_de_perda():
    heur = _res([_q(i) for i in range(1, 11)])
    ai = _res([_q(i, correct="B") for i in range(1, 11)])
    res, metodo, aviso = _rodar(heur, ai)
    assert res["found"] == 10 and res["with_answer"] == 10
    assert metodo.startswith("IA")


def test_modo_always_nao_substitui_perdendo_questao():
    heur = _res([_q(i, correct="A") for i in range(1, 11)])
    ai = _res([_q(1, correct="A")])
    res, metodo, aviso = _rodar(heur, ai, mode="always")
    assert res["found"] == 10, res


def test_ia_sem_nada_mantem_leitor():
    heur = _res([_q(i) for i in range(1, 4)])
    ai = _res([])
    res, metodo, aviso = _rodar(heur, ai)
    assert res["found"] == 3 and metodo == "leitor automático"
