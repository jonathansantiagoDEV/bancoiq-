"""S-661: "Gabarito apos o julgamento dos recursos: B" inline
(forma comum de banca ao republicar o gabarito) vazava grudado
na alternativa E e a letra era perdida, embora "apos recursos"
ja valesse inline (S-649). Idem sem artigo, com "depois do
julgamento", "Resposta ..." e o titulo da tabela. Anulada sai
da E e duplo segue sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-teste.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _q(gab):
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\n{gab}")
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]


def test_gabarito_apos_julgamento_recursos_inline():
    for gab in ("Gabarito após o julgamento dos recursos: B",
                "Gabarito apos julgamento dos recursos: B",
                "Gabarito depois do julgamento dos recursos: B",
                "Gabarito após os recursos: B",
                "Gabarito oficial após o julgamento dos recursos: B",
                "Resposta após o julgamento dos recursos: B"):
        q = _q(gab)
        assert q["correct"] == "B", gab
        assert q["options"]["E"] == "quinta opcao", gab


def test_titulo_tabela_apos_julgamento_nao_vaza_na_e():
    r = parse_questions(
        f"Questão 1. {_ENUN}\n{_OPTS}\nQuestão 2. {_ENUN}\n{_OPTS}\n"
        "GABARITO APÓS O JULGAMENTO DOS RECURSOS\n1-B 2-C")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "C"], r
    assert r["questions"][1]["options"]["E"] == "quinta opcao", r


def test_apos_julgamento_anulada_e_duplo_sem_gabarito():
    for gab in ("Gabarito após o julgamento dos recursos: anulada",
                "Gabarito após o julgamento dos recursos: B ou C"):
        q = _q(gab)
        assert q["correct"] is None, gab
        assert q["options"]["E"] == "quinta opcao", gab


if __name__ == "__main__":
    test_gabarito_apos_julgamento_recursos_inline()
    test_titulo_tabela_apos_julgamento_nao_vaza_na_e()
    test_apos_julgamento_anulada_e_duplo_sem_gabarito()
    print("S-661 OK")
