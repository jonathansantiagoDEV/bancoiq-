"""S-310: Certo/Errado com alternativas explicitas A) Certo / B) Errado
perdia o gabarito nos tres lugares (parsing, curadoria, answer_key),
sobretudo com pontuacao final ("A) Certo." / "B) Errado.").
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import curadoria
from app.services.answer_key import apply_key
from app.services.parsing import parse_questions

ENUNCIADO = "Julgue o item a seguir acerca do tema apresentado neste enunciado."


def _parse(alternativas, gabarito=None):
    texto = f"1. {ENUNCIADO}\n" + "\n".join(alternativas)
    if gabarito:
        texto += f"\nGabarito: {gabarito}"
    res = parse_questions(texto + "\n")
    assert res["found"] == 1, res
    return res["questions"][0]


def test_parsing_certo_errado_explicito_gabarito_por_extenso():
    q = _parse(["A) Certo", "B) Errado"], "CERTO")
    assert q["correct"] == "A", q
    q = _parse(["A) Certo", "B) Errado"], "ERRADO")
    assert q["correct"] == "B", q


def test_parsing_certo_errado_explicito_gabarito_c_e():
    # Gabarito C/E de item Certo/Errado aponta p/ alternativa C/E vazia:
    # tem que mapear C->A, E->B em vez de zerar.
    q = _parse(["A) Certo", "B) Errado"], "C")
    assert q["correct"] == "A", q
    q = _parse(["A) Certo", "B) Errado"], "E")
    assert q["correct"] == "B", q


def test_parsing_certo_errado_com_pontuacao_e_caixa():
    q = _parse(["A) certo.", "B) errado."], "E")
    assert q["correct"] == "B", q
    q = _parse(["A) Certo.", "B) Errado."], "CERTO")
    assert q["correct"] == "A", q


def test_parsing_sem_gabarito_nao_inventa():
    q = _parse(["A) Certo.", "B) Errado."])
    assert q["correct"] is None, q


def test_parsing_certo_errado_sem_alternativas_preservado():
    # S-279: item sem alternativas explicitas continua virando A/B.
    q = _parse([], "CERTO")
    assert q["options"]["A"] == "Certo" and q["options"]["B"] == "Errado", q
    assert q["correct"] == "A", q


def test_parsing_questao_a_e_normal_preservada():
    alts = [f"{L}) alternativa {L} do item" for L in "ABCDE"]
    q = _parse(alts, "C")
    assert q["correct"] == "C", q
    # CERTO em questao A-E comum nao vira letra inventada
    q = _parse(alts, "CERTO")
    assert q["correct"] is None, q


def test_curadoria_certo_errado_com_pontuacao_sem_problema():
    q = {"statement": ENUNCIADO,
         "options": {"A": "Certo.", "B": "Errado.", "C": "", "D": "", "E": ""},
         "correct": "A"}
    assert curadoria.problemas(q) == [], curadoria.problemas(q)
    q["options"] = {"A": "certo,", "B": "ERRADO;", "C": "", "D": "", "E": ""}
    q["correct"] = "B"
    assert curadoria.problemas(q) == [], curadoria.problemas(q)


def _q_answer_key(**opts):
    base = {f"option_{l}": "" for l in "abcde"}
    base.update(opts)
    return SimpleNamespace(
        source_question_number="1", correct_option=None,
        answer_verified=False, needs_review=False, review_reasons="",
        **base)


def test_answer_key_certo_errado_com_pontuacao_gabarito_c_e():
    q = _q_answer_key(option_a="Certo.", option_b="Errado.")
    assert apply_key([q], {1: "C"}) == 1
    assert q.correct_option == "A" and q.answer_verified
    q = _q_answer_key(option_a="Certo.", option_b="Errado.")
    assert apply_key([q], {1: "E"}) == 1
    assert q.correct_option == "B" and q.answer_verified


def test_answer_key_certo_errado_com_pontuacao_gabarito_por_extenso():
    q = _q_answer_key(option_a="certo.", option_b="errado.")
    assert apply_key([q], {1: "ERRADO"}) == 1
    assert q.correct_option == "B"
