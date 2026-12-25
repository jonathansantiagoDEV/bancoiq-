"""S-203 varredura 2026-12-24: limpar_campo apaga sinal da alternativa.

O corte final de separadores (strip de " |–—-") tratava conteudo como
lixo de borda: alternativa "-5" virava "5" (duplicando a alternativa
"5" e mudando a resposta certa) e "|x|" virava "x". Separador solto
com espaco ("| texto |", "- texto") continua sendo limpo.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import curadoria, saneamento  # noqa: E402


def test_numero_negativo_e_modulo_intactos():
    assert curadoria.limpar_campo("-5") == "-5"
    assert curadoria.limpar_campo("–10 graus") == "–10 graus"
    assert curadoria.limpar_campo("|x|") == "|x|"
    assert curadoria.limpar_campo("|-5|") == "|-5|"


def test_separador_solto_continua_limpo():
    assert curadoria.limpar_campo("| texto da alternativa |") == \
        "texto da alternativa"
    assert curadoria.limpar_campo("- texto da alternativa") == \
        "texto da alternativa"


def test_importacao_com_negativos_sem_duplicar():
    q = {"statement": "Qual e o saldo final da conta apos o debito?",
         "options": {"A": "-5", "B": "-10", "C": "5", "D": "10",
                     "E": "0"},
         "correct": "A", "subject": "Matematica", "topic": "Saldo",
         "explanation": "Comentario completo da questao."}
    saneamento.curar(q)
    assert q["options"]["A"] == "-5" and q["options"]["B"] == "-10", q
    assert q["problems"] == [] and q["correct"] == "A", q


if __name__ == "__main__":
    test_numero_negativo_e_modulo_intactos()
    test_separador_solto_continua_limpo()
    test_importacao_com_negativos_sem_duplicar()
