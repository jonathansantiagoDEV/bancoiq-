"""S-382: alternativas numeradas ("1) ... 5)", "(1) ...",
"1. ...") em vez de A-E nao achavam questao nenhuma (0).
Fallback so quando o leitor com letras nao acha nada: lista
numerada no enunciado de questao com A-E nao vira alternativa.
Gabarito continua vindo do arquivo (letra), nunca inventado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions


def _texto(fmt, n_opts=5):
    return "".join(
        f"QUESTÃO {q}\nEnunciado da questao {q} sobre o tema "
        "proposto para analise.\n"
        + "\n".join(fmt(i) for i in range(1, n_opts + 1))
        + "\nGabarito: B\n\n" for q in range(1, 4))


def test_alternativas_numericas_formatos():
    for fmt in (lambda i: f"{i}) alternativa numero {i} do enunciado",
                lambda i: f"({i}) alternativa numero {i} do enunciado",
                lambda i: f"{i}. alternativa numero {i} do enunciado",
                lambda i: f"{i} - alternativa numero {i} do enunciado"):
        r = parse_questions(_texto(fmt))
        assert r["found"] == 3, r
        q = r["questions"][0]
        assert q["options"]["A"] == "alternativa numero 1 do enunciado", r
        assert q["options"]["E"] == "alternativa numero 5 do enunciado", r
        assert [x["correct"] for x in r["questions"]] == ["B"] * 3, r


def test_alternativas_numericas_quatro_e_sem_gabarito():
    r = parse_questions(_texto(
        lambda i: f"{i}) alternativa numero {i} do enunciado", 4)
        .replace("Gabarito: B\n", ""))
    assert r["found"] == 3, r
    assert r["questions"][0]["options"]["D"] == \
        "alternativa numero 4 do enunciado", r
    assert r["questions"][0]["options"]["E"] == "", r
    # sem gabarito no arquivo: None (Curadoria), nunca inventado
    assert [x["correct"] for x in r["questions"]] == [None] * 3, r


def test_lista_numerada_no_enunciado_com_letras_nao_desloca():
    texto = "".join(
        f"QUESTÃO {q}\nConsidere os itens a seguir sobre o tema:\n"
        "1. primeiro item do enunciado\n"
        "2. segundo item do enunciado\n"
        "3. terceiro item do enunciado\n"
        "4. quarto item do enunciado\n"
        "A) primeira alternativa\nB) segunda alternativa\n"
        "C) terceira alternativa\nD) quarta alternativa\n"
        "E) quinta alternativa\nGabarito: C\n\n"
        for q in range(1, 4))
    r = parse_questions(texto)
    assert r["found"] == 3, r
    assert r["questions"][0]["options"]["A"] == "primeira alternativa", r
    assert [x["correct"] for x in r["questions"]] == ["C"] * 3, r
