"""S-338: Gabarito: "B" (letra entre aspas) nao era reconhecido e
a questao ia para Curadoria sem gabarito."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import parsing

TEXTO = """QUESTÃO 1
Qual a capital do Brasil?
A) Rio de Janeiro
B) Brasília
C) São Paulo
D) Salvador
E) Recife
Gabarito: "B"
"""

def test_gabarito_entre_aspas():
    qs = parsing.parse_questions(TEXTO)["questions"]
    assert qs and qs[0].get("correct") == "B", qs

def test_gabarito_aspas_simples_e_curvas():
    for marca in ("'C'", "\u201cC\u201d"):
        qs = parsing.parse_questions(TEXTO.replace('"B"', marca))["questions"]
        assert qs and qs[0].get("correct") == "C", (marca, qs)
