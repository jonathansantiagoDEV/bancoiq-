"""S-440: duplicata conflitante na mesma tabela/matriz de gabarito
("1-B 1-C 2-A 3-D", "Q1: B Q1: C") pegava uma das letras em
silencio (primeira no denso/solto, ultima na coluna/matriz) —
gabarito inventado, como o duplo do S-417. Conflito = sem
gabarito p/ aquele numero (Curadoria); duplicata que concorda
continua valendo e tabela titulada posterior (preliminar ->
definitivo) continua atualizando."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_BASE = """QUESTÃO 1. Enunciado um bem longo para testar o parser aqui?
A) alfa um
B) beta um
C) gama um
D) delta um
E) epsilon um
QUESTÃO 2. Enunciado dois bem longo para testar o parser aqui?
A) alfa dois
B) beta dois
C) gama dois
D) delta dois
E) epsilon dois
QUESTÃO 3. Enunciado tres bem longo para testar o parser aqui?
A) alfa tres
B) beta tres
C) gama tres
D) delta tres
E) epsilon tres
"""


def test_arquivo_separado_conflito_fora():
    for texto in ("1-B 1-C 2-A 3-D",
                  "1-B 2-A 3-D\n1-C 2-A 3-D",
                  "Q1: B Q1: C Q2: A Q3: D",
                  "1 1 2 3\nB C A D"):
        chave = extract_key(texto)
        assert 1 not in chave, (texto, chave)
        assert chave.get(2) == "A" and chave.get(3) == "D", (texto, chave)


def test_arquivo_separado_duplicata_que_concorda_vale():
    chave = extract_key("1-B 1-B 2-A 3-D")
    assert chave == {1: "B", 2: "A", 3: "D"}, chave


def test_tabela_na_prova_conflito_fora():
    for extra in ("GABARITO\n1-B 1-C 2-A 3-D",
                  "1-B 1-C 2-A 3-D",
                  "Q1: B Q1: C Q2: A Q3: D"):
        qs = parse_questions(_BASE + extra + "\n")["questions"]
        assert [q["correct"] for q in qs] == [None, "A", "D"], (extra, qs)


def test_preliminar_definitivo_continua_atualizando():
    qs = parse_questions(
        _BASE + "GABARITO PRELIMINAR\n1-B 2-C 3-D\n"
        "GABARITO DEFINITIVO\n1-C 2-C 3-D\n")["questions"]
    assert [q["correct"] for q in qs] == ["C", "C", "D"], qs
