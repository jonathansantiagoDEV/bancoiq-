"""S-350: texto-base compartilhado ("Texto para as questoes 1 e 2",
"Considere o texto a seguir...") sumia do enunciado das questoes
importadas. O texto-base tem de acompanhar as questoes que ele
referencia, sem vazar para a questao seguinte independente."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

BASE = "A biblioteca municipal abriu aos domingos para atender estudantes trabalhadores."


def _opts(tag):
    return "\n".join(f"{L}) opcao {tag} {L.lower()}" for L in "ABCDE")


def test_texto_para_as_questoes_1_e_2():
    texto = f"""Texto para as questões 1 e 2
{BASE}
1. De acordo com o texto, a biblioteca passou a abrir:
{_opts("alfa")}
Gabarito: B
2. O público mencionado no texto é formado por:
{_opts("beta")}
Gabarito: B
3. Questão independente sobre outro assunto qualquer aqui:
{_opts("gama")}
Gabarito: A
"""
    res = parse_questions(texto)
    assert res["found"] == 3, res
    q1, q2, q3 = res["questions"]
    assert BASE in q1["statement"], q1
    assert BASE in q2["statement"], q2
    assert BASE not in q3["statement"], q3
    assert "De acordo com o texto" in q1["statement"]
    assert q1["correct"] == "B" and q2["correct"] == "B" and q3["correct"] == "A"


def test_considere_o_texto_a_seguir_questoes_1_e_2():
    texto = f"""Considere o texto a seguir para responder às questões 1 e 2.
"{BASE}"
1. Segundo o texto, a biblioteca abriu:
{_opts("alfa")}
Gabarito: B
2. Os estudantes mencionados são:
{_opts("beta")}
Gabarito: C
3. Questão independente sobre outro assunto qualquer aqui:
{_opts("gama")}
Gabarito: A
"""
    res = parse_questions(texto)
    assert res["found"] == 3, res
    q1, q2, q3 = res["questions"]
    assert "biblioteca municipal abriu aos domingos" in q1["statement"], q1
    assert "biblioteca municipal abriu aos domingos" in q2["statement"], q2
    assert "biblioteca municipal" not in q3["statement"], q3


def test_texto_base_no_meio_da_prova_nao_polui_anterior():
    texto = f"""1. Questão inicial independente sobre o tema alfa aqui:
{_opts("alfa")}
Gabarito: A
Texto para as questões 2 e 3
{BASE}
2. De acordo com o texto, a biblioteca passou a abrir:
{_opts("beta")}
Gabarito: B
3. O público mencionado no texto é formado por:
{_opts("gama")}
Gabarito: B
4. Questão final independente sobre outro assunto aqui:
{_opts("delta")}
Gabarito: E
"""
    res = parse_questions(texto)
    assert res["found"] == 4, res
    q1, q2, q3, q4 = res["questions"]
    assert BASE not in q1["statement"], q1
    assert all(BASE not in v for v in q1["options"].values()), q1
    assert BASE in q2["statement"] and BASE in q3["statement"], (q2, q3)
    assert BASE not in q4["statement"], q4


def test_considere_sem_numeros_acompanha_quem_referencia_o_texto():
    texto = f"""Considere o texto a seguir.
{BASE}
1. De acordo com o texto, a biblioteca passou a abrir:
{_opts("alfa")}
Gabarito: B
2. Segundo o texto, o público atendido é formado por:
{_opts("beta")}
Gabarito: B
3. Questão independente sobre outro assunto qualquer aqui:
{_opts("gama")}
Gabarito: A
"""
    res = parse_questions(texto)
    assert res["found"] == 3, res
    q1, q2, q3 = res["questions"]
    assert BASE in q1["statement"] and BASE in q2["statement"], (q1, q2)
    assert BASE not in q3["statement"], q3


def test_sem_texto_base_enunciado_intacto():
    texto = f"""1. Questão normal sem texto-base algum neste arquivo:
{_opts("alfa")}
Gabarito: A
2. Outra questão normal sem texto-base algum aqui:
{_opts("beta")}
Gabarito: B
"""
    res = parse_questions(texto)
    assert res["found"] == 2, res
    assert res["questions"][0]["statement"] == \
        "Questão normal sem texto-base algum neste arquivo:", res
