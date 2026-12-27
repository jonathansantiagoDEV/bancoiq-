"""S-327 GRAVE: "Gabarito: a lei preve..." inventava gabarito A —
o artigo "a" apos o separador casava como letra. Correcao: letra
minuscula solta so sozinha ou com pontuacao; com texto depois,
maiuscula (como no ramo sem separador).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions


def _questao(n, gabarito):
    return (f"QUESTAO {n}. Enunciado da questao {n} sobre o tema "
            "proposto para analise do candidato.\n"
            "A) primeira alternativa\nB) segunda alternativa\n"
            "C) terceira alternativa\nD) quarta alternativa\n"
            f"E) quinta alternativa\n{gabarito}\n")


def test_artigo_a_nao_vira_gabarito():
    texto = (_questao(1, "Gabarito: a lei preve a segunda alternativa "
                         "como correta")
             + _questao(2, "Gabarito: B") + _questao(3, "Gabarito: B"))
    r = parse_questions(texto)
    por_numero = {q["number"]: q["correct"] for q in r["questions"]}
    assert por_numero[1] is None, r
    assert por_numero[2] == "B" and por_numero[3] == "B", r


def test_minuscula_sozinha_segue_valendo():
    texto = (_questao(1, "Gabarito: b") + _questao(2, "Gabarito: c.")
             + _questao(3, "Gabarito: B"))
    r = parse_questions(texto)
    por_numero = {q["number"]: q["correct"] for q in r["questions"]}
    assert por_numero == {1: "B", 2: "C", 3: "B"}, r
