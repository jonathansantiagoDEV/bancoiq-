"""S-373: gabarito com letra MINUSCULA entre aspas ("Gabarito: 'b'",
'Gabarito: "b"') nao era reconhecido — S-338 cobriu maiuscula entre
aspas, mas o lookahead da minuscula em ANS_ESTRITO (S-327) nao
aceitava a aspa de fechamento. A linha vazava na alternativa E e a
questao ia para a Curadoria sem gabarito. Mesmo defeito no CSV
(_csv_gabarito com "'b'")."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import parsing
from app.services.ingestion import _csv_gabarito, _csv_texto

TEXTO = """QUESTÃO 1
Qual a capital do Brasil?
A) Rio de Janeiro
B) Brasília
C) São Paulo
D) Salvador
E) Recife
Gabarito: 'b'
"""


def test_gabarito_minuscula_aspas_simples():
    qs = parsing.parse_questions(TEXTO)["questions"]
    assert qs and qs[0].get("correct") == "B", qs
    assert qs[0]["options"]["E"] == "Recife", qs


def test_gabarito_minuscula_aspas_duplas_e_curvas():
    for marca in ('"c"', "“c”"):
        qs = parsing.parse_questions(
            TEXTO.replace("'b'", marca))["questions"]
        assert qs and qs[0].get("correct") == "C", (marca, qs)
        assert qs[0]["options"]["E"] == "Recife", (marca, qs)


def test_gabarito_minuscula_sem_aspas_continua():
    # S-327 nao regride: minuscula solta vale, artigo "a" nao vira A
    qs = parsing.parse_questions(
        TEXTO.replace("'b'", "b"))["questions"]
    assert qs and qs[0].get("correct") == "B", qs
    qs = parsing.parse_questions(
        TEXTO.replace("Gabarito: 'b'",
                      "Gabarito: a lei preve a capital"))["questions"]
    assert qs and qs[0].get("correct") is None, qs


def test_csv_gabarito_minuscula_entre_aspas():
    opcoes = {"A": "um", "B": "dois", "C": "tres"}
    assert _csv_gabarito("'b'", opcoes) == "B"
    assert _csv_gabarito('"c"', opcoes) == "C"
    texto = _csv_texto(
        "enunciado;alternativa_a;alternativa_b;alternativa_c;gabarito\n"
        "Qual o prazo previsto em lei?;10 dias;20 dias;30 dias;'b'\n",
        ".csv")
    qs = parsing.parse_questions(texto)["questions"]
    assert qs and qs[0].get("correct") == "B", qs
