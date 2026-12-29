"""S-447: gabarito com separador "=" ou "→" ("Gabarito = B",
"Resposta → B", tabela "1 → B 2 → C") vazava grudado na
alternativa E / era perdido, embora "1 = B" na tabela ja
valesse. Sao separadores do mesmo par numero-letra e da mesma
cabeca inline dos formatos aceitos (":"/"-"). Prosa com seta
sem cabeca de gabarito nao inventa gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(n, tail=""):
    return (f"{n}. Assinale a alternativa correta sobre o tema "
            f"apresentado no enunciado.\n{_OPTS}"
            + (f"\n{tail}" if tail else ""))


def test_gabarito_inline_igual_e_seta():
    for tail in ("Gabarito = B", "Gabarito → B", "Resposta → B",
                 "Resposta = B"):
        q = parse_questions(_questao(1, tail))["questions"][0]
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_tabela_seta_no_texto_e_no_arquivo_separado():
    texto = "\n\n".join(_questao(n) for n in (1, 2, 3))
    texto += "\n\nGABARITO\n1 → B 2 → C 3 → D"
    r = parse_questions(texto)
    assert [q["correct"] for q in r["questions"]] == ["B", "C", "D"]
    assert extract_key("1 → B 2 → C 3 → D") == {1: "B", 2: "C", 3: "D"}
    assert extract_key("GABARITO\n1 → B\n2 → C\n3 → D") == \
        {1: "B", 2: "C", 3: "D"}


def test_seta_em_prosa_nao_inventa_gabarito():
    q = parse_questions(_questao(
        1, "O prazo corre da publicacao → contagem em dias uteis."
    ))["questions"][0]
    assert q["correct"] is None
