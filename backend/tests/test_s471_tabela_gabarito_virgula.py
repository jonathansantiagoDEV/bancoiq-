"""S-471: tabela de gabarito com virgula entre numero e letra
("1,B;2,C", formato CSV colado) nao era lida -- as questoes
vinham sem gabarito, embora "1-B 2-C" e "1/B 2/C" ja valessem.
Virgula so vale como separador do par na linha densa de
tabela (mesma guarda anti-prosa do S-257); duplicata
conflitante segue sem gabarito (S-440, Curadoria)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_tabela_virgula_no_fim_da_prova():
    texto = (f"1. {_ENUN}\n{_OPTS}\n\n2. {_ENUN}\n{_OPTS}\n\n"
             "Gabarito: 1,B;2,C")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["correct"] for q in r["questions"]] == ["B", "C"]


def test_tabela_virgula_arquivo_separado():
    assert extract_key("1,B;2,C;3,D") == {1: "B", 2: "C", 3: "D"}


def test_tabela_virgula_conflito_sem_gabarito():
    # S-440: "1,B" e "1,C" na mesma tabela nao escolhe em silencio
    assert extract_key("1,B;1,C;2,D") == {2: "D"}


def test_virgula_em_prosa_nao_inventa_gabarito():
    texto = (f"1. {_ENUN}\n{_OPTS}\n\n"
             "Nos itens 1, B e 2, C do texto de apoio consta a regra.")
    q = parse_questions(texto)["questions"][0]
    assert q["correct"] is None
