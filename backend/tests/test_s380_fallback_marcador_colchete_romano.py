"""S-380: arquivo cujas questoes so sao marcadas "[1]" ou com
numeral romano ("I.", "II)") nao achava questao nenhuma (0).
Fallback so quando o leitor normal nao acha nada: itens romanos
dentro do enunciado de questao normal nao viram questao."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _bloco(rotulo, i):
    return (f"{rotulo} Enunciado da questao {i} sobre o tema "
            f"proposto para analise detalhada.\n{_OPTS}"
            "Gabarito: B\n\n")


def test_marcador_colchete_n():
    r = parse_questions("".join(_bloco(f"[{i}]", i)
                                for i in range(1, 5)))
    assert r["found"] == 4, r
    assert [q["number"] for q in r["questions"]] == [1, 2, 3, 4], r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 4, r
    assert r["questions"][0]["options"]["E"] == "quinta alternativa", r


def test_marcador_romano():
    for formato in ("{}.", "{})"):
        r = parse_questions("".join(
            _bloco(formato.format(rom), i)
            for i, rom in enumerate(["I", "II", "III", "IV"], 1)))
        assert r["found"] == 4, r
        assert [q["number"] for q in r["questions"]] == [1, 2, 3, 4], r
        assert [q["correct"] for q in r["questions"]] == ["B"] * 4, r


def test_romano_dentro_do_enunciado_nao_desloca():
    texto = "".join(
        f"QUESTÃO {i}\nConsidere as afirmativas a seguir sobre o "
        f"tema proposto:\nI. primeira afirmativa do enunciado\n"
        f"II. segunda afirmativa do enunciado\n"
        f"III. terceira afirmativa do enunciado\n{_OPTS}"
        "Gabarito: C\n\n" for i in range(1, 4))
    r = parse_questions(texto)
    assert r["found"] == 3, r
    assert [q["number"] for q in r["questions"]] == [1, 2, 3], r
    assert [q["correct"] for q in r["questions"]] == ["C"] * 3, r
