"""S-202 varredura 2026-12-24: curar quebra com questao malformada.

problemas/avisos ja toleram malformado desde S-160/S-196, mas
saneamento.curar assumia o formato do parser: sem "options" (ou
options nao-dict), campo nao-texto (enunciado/alternativa/topico
numero) derrubava a importacao inteira com KeyError/AttributeError/
TypeError em vez de a questao ir para a Curadoria com motivo legivel.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import saneamento  # noqa: E402


def _boa():
    return {"statement": "Questao valida sobre direitos fundamentais?",
            "options": {"A": "Um", "B": "Dois", "C": "Tres",
                        "D": "Quatro", "E": "Cinco"},
            "correct": "A", "subject": "Direito Constitucional",
            "topic": "Direitos fundamentais",
            "explanation": "Comentario completo da questao."}


def test_sem_options_vai_para_curadoria_sem_quebrar():
    q = _boa()
    del q["options"]
    saneamento.curar(q)
    assert q["options"] == {L: "" for L in "ABCDE"}
    assert q["correct"] is None
    assert any("alternativas faltando" in p for p in q["problems"]), q["problems"]


def test_options_e_campos_nao_texto_sem_quebrar():
    q = _boa()
    q["options"] = ["Um", "Dois"]
    q["statement"] = 12345
    q["explanation"] = 678
    q["topic"] = 90
    saneamento.curar(q)
    assert q["options"] == {L: "" for L in "ABCDE"}
    assert q["statement"] == "" and q["explanation"] == ""
    assert q["problems"], q


def test_alternativa_nao_texto_vira_vazia_e_boa_intacta():
    q = _boa()
    q["options"]["B"] = 42
    saneamento.curar(q)
    assert q["options"]["B"] == ""
    assert any("alternativas faltando" in p for p in q["problems"]), q["problems"]
    boa = saneamento.curar(_boa())
    assert boa["problems"] == [] and boa["correct"] == "A", boa


if __name__ == "__main__":
    test_sem_options_vai_para_curadoria_sem_quebrar()
    test_options_e_campos_nao_texto_sem_quebrar()
    test_alternativa_nao_texto_vira_vazia_e_boa_intacta()
    print("PASS test_s202_curar_malformada")
