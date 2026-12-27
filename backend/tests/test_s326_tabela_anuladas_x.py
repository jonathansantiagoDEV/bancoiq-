"""S-326 GRAVE: tabela de gabarito com varias anuladas (n-X) era
rejeitada inteira (pares X sobravam no resto e estouravam o teto):
todos os gabaritos somiam justo em prova com muitas anulacoes.
Correcao: X/* e par valido descartado do resultado.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions


def _questao(n):
    return (f"QUESTAO {n}. Enunciado da questao {n} sobre o tema "
            "proposto para analise do candidato.\n"
            "A) primeira alternativa\nB) segunda alternativa\n"
            "C) terceira alternativa\nD) quarta alternativa\n"
            "E) quinta alternativa\n")


def test_tabela_com_muitas_anuladas_nao_some():
    texto = "".join(_questao(n) for n in range(1, 21))
    pares = " ".join(f"{n}-{'X' if n % 2 else 'B'}" for n in range(1, 21))
    texto += f"GABARITO\n{pares}\n"
    r = parse_questions(texto)
    assert r["found"] == 20, r["found"]
    assert r["with_answer"] == 10, r
    assert all(q["correct"] == "B" for q in r["questions"]
               if q["number"] % 2 == 0), r
    assert all(q["correct"] is None for q in r["questions"]
               if q["number"] % 2 == 1), r


def test_extract_key_com_anuladas():
    pares = " ".join(f"{n}-{'X' if n % 2 else 'B'}" for n in range(1, 21))
    chave = extract_key(f"GABARITO\n{pares}\n")
    assert chave == {n: "B" for n in range(2, 21, 2)}, chave
