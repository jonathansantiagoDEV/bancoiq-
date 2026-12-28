"""S-356: questao sem o marcador B (A, C, D, E) sumia inteira --
pior: com "Gabarito: C" virava Certo/Errado inventado (A=Certo).
A questao tem de sobreviver com B vazia, sem inventar alternativa
nem gabarito, sinalizada para a Curadoria (needs_review via
saneamento.curar -> problemas "alternativas faltando: B")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions
from app.services import saneamento


def _prova(gabarito_q2):
    return f"""1. Questão normal inicial para formar a cadeia da prova:
A) opcao inicial um
B) opcao inicial dois
C) opcao inicial tres
D) opcao inicial quatro
E) opcao inicial cinco
Gabarito: A
2. Questão cuja alternativa B está ilegível ou faltando:
A) alternativa alfa presente
C) alternativa charlie presente
D) alternativa delta presente
E) alternativa eco presente
Gabarito: {gabarito_q2}
3. Questão normal final para formar a cadeia da prova:
A) opcao final um
B) opcao final dois
C) opcao final tres
D) opcao final quatro
E) opcao final cinco
Gabarito: E
"""


def test_sem_b_sobrevive_sinalizada_para_curadoria():
    res = parse_questions(_prova("C"))
    assert res["found"] == 3, res
    q2 = res["questions"][1]
    assert q2["options"]["A"] == "alternativa alfa presente", q2
    assert q2["options"]["B"] == "", q2
    assert q2["options"]["C"] == "alternativa charlie presente", q2
    assert q2["options"]["D"] == "alternativa delta presente", q2
    assert q2["options"]["E"] == "alternativa eco presente", q2
    assert q2["correct"] == "C", q2
    saneamento.curar(q2)
    assert any("alternativas faltando" in p and "B" in p
               for p in q2["problems"]), q2["problems"]


def test_sem_b_gabarito_b_nao_inventa_nem_alternativa_nem_gabarito():
    res = parse_questions(_prova("B"))
    assert res["found"] == 3, res
    q2 = res["questions"][1]
    assert q2["options"]["B"] == "", q2
    assert q2["correct"] is None, q2
    saneamento.curar(q2)
    assert q2["problems"], q2


def test_referencia_interna_nao_desloca_alternativas():
    # "C) ..." dentro do texto da alternativa A (referencia a alinea)
    # nao pode roubar o lugar das alternativas reais B-E.
    texto = """1. Questão sobre a alínea mencionada no enunciado aqui:
A) conforme a regra citada a seguir
C) alínea do inciso primeiro do artigo
B) segunda alternativa real
C) terceira alternativa real
D) quarta alternativa real
E) quinta alternativa real
Gabarito: B
2. Outra questão normal para formar a cadeia da prova aqui:
A) opcao normal um
B) opcao normal dois
C) opcao normal tres
D) opcao normal quatro
E) opcao normal cinco
Gabarito: A
3. Terceira questão normal para formar a cadeia da prova:
A) opcao tres um
B) opcao tres dois
C) opcao tres tres
D) opcao tres quatro
E) opcao tres cinco
Gabarito: E
"""
    res = parse_questions(texto)
    assert res["found"] == 3, res
    q1 = res["questions"][0]
    assert q1["options"]["B"] == "segunda alternativa real", q1
    assert q1["options"]["C"] == "terceira alternativa real", q1
    assert q1["correct"] == "B", q1
