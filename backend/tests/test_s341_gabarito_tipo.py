"""S-341: gabarito por Tipo de prova (Tipo 1 / Tipo 2).

- Titulo "GABARITO - TIPO 1" nao era reconhecido: tabela ignorada.
- Com Tipo 1 E Tipo 2 no mesmo arquivo, a segunda tabela
  sobrescrevia a primeira (ou a primeira vencia em silencio):
  gabarito errado aplicado sem aviso. Sem saber o tipo da prova
  do usuario, so vale resposta em que TODOS os tipos concordam;
  divergente fica sem gabarito (Curadoria), nunca chute."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

QUESTOES = "\n".join(
    f"{n}. Enunciado da questao numero {n} sobre o tema tratado aqui:\n"
    "A) primeira alternativa do item\nB) segunda alternativa do item\n"
    "C) terceira alternativa do item\nD) quarta alternativa do item\n"
    "E) quinta alternativa do item"
    for n in (1, 2, 3))


def test_titulo_gabarito_tipo_1_reconhecido():
    texto = QUESTOES + "\nGABARITO - TIPO 1\n1-B 2-C 3-D\n"
    res = parse_questions(texto)
    assert [q["correct"] for q in res["questions"]] == ["B", "C", "D"], res


def test_tipo_1_e_tipo_2_nao_sobrescreve():
    # Q1 diverge (B x E): sem gabarito. Q2/Q3 concordam: valem.
    texto = (QUESTOES + "\nGABARITO - TIPO 1\n1-B 2-C 3-D\n"
             "GABARITO - TIPO 2\n1-E 2-C 3-D\n")
    res = parse_questions(texto)
    assert [q["correct"] for q in res["questions"]] == [None, "C", "D"], res


def test_subtitulo_tipo_dentro_do_gabarito():
    texto = (QUESTOES + "\nGABARITO\nTIPO 1\n1-B 2-C 3-D\n"
             "TIPO 2\n1-E 2-C 3-D\n")
    res = parse_questions(texto)
    assert [q["correct"] for q in res["questions"]] == [None, "C", "D"], res


def test_arquivo_gabarito_separado_com_dois_tipos():
    chave = extract_key("GABARITO - TIPO 1\n1-B 2-C 3-D\n"
                        "GABARITO - TIPO 2\n1-E 2-C 3-D\n")
    assert chave == {2: "C", 3: "D"}, chave


def test_arquivo_gabarito_separado_um_tipo_so():
    chave = extract_key("GABARITO TIPO 2\n1-E 2-C 3-D\n")
    assert chave == {1: "E", 2: "C", 3: "D"}, chave
