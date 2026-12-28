"""S-374: "Gabarito: questão anulada", "Gabarito: sem resposta" e
"Gabarito: *" nao casavam ANSWER_NULL ("*" estava na regex, mas o
\\b final nunca casa apos asterisco) e a linha vazava grudada na
ultima alternativa ("cinco Gabarito: questão anulada"), poluindo a
questao que vai para a Curadoria. Anulada continua SEM gabarito —
nunca inventar letra."""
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
Gabarito: questão anulada

QUESTÃO 2
Qual a capital da Franca?
A) Londres
B) Paris
C) Roma
D) Madri
E) Berlim
Gabarito: B
"""


def test_questao_anulada_nao_vaza_na_alternativa():
    qs = parsing.parse_questions(TEXTO)["questions"]
    assert len(qs) == 2, qs
    assert qs[0].get("correct") is None, qs
    assert qs[0]["options"]["E"] == "Recife", qs
    assert qs[1].get("correct") == "B", qs


def test_sem_resposta_e_asterisco_nao_vazam():
    for marca in ("sem resposta", "sem resposta.", "*",
                  "questao anulada", "resposta: questão anulada"):
        linha = marca if marca.startswith("resposta") \
            else f"Gabarito: {marca}"
        qs = parsing.parse_questions(TEXTO.replace(
            "Gabarito: questão anulada", linha))["questions"]
        assert qs and qs[0].get("correct") is None, (marca, qs)
        assert qs[0]["options"]["E"] == "Recife", (marca, qs)


def test_anulada_simples_continua_sem_gabarito():
    for marca in ("anulada", "ANULADA.", "X", "nula", "sem gabarito"):
        qs = parsing.parse_questions(TEXTO.replace(
            "Gabarito: questão anulada",
            f"Gabarito: {marca}"))["questions"]
        assert qs and qs[0].get("correct") is None, (marca, qs)
        assert qs[0]["options"]["E"] == "Recife", (marca, qs)
