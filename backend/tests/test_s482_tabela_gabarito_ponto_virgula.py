"""S-482: tabela de gabarito com ponto-e-virgula entre numero
e letra ("1;C 2;D", planilha/CSV brasileiro colado) nao era
lida -- as questoes vinham sem gabarito, embora "1,C" (S-471)
e "1-C" ja valessem. So vale na linha densa de tabela (mesma
guarda anti-prosa do S-257); conflito segue sem gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_tabela_ponto_virgula_no_fim_da_prova():
    texto = "\n\n".join(f"{n}. {_ENUN}\n{_OPTS}" for n in (1, 2, 3))
    texto += "\n\nGABARITO\n1;C 2;D 3;B"
    r = parse_questions(texto)
    assert r["found"] == 3
    assert [q["correct"] for q in r["questions"]] == ["C", "D", "B"]
    assert r["questions"][2]["options"]["E"] == "quinta opcao"


def test_tabela_ponto_virgula_arquivo_separado():
    assert extract_key("1;C;2;D;3;B") == {1: "C", 2: "D", 3: "B"}
    assert extract_key("1; C\n2; D\n3; B") == {1: "C", 2: "D", 3: "B"}


def test_tabela_ponto_virgula_conflito_sem_gabarito():
    # S-440: "1;B" e "1;C" na mesma tabela nao escolhe em silencio
    assert extract_key("1;B;1;C;2;D") == {2: "D"}


def test_ponto_virgula_em_prosa_nao_inventa_gabarito():
    texto = (f"1. {_ENUN}\n{_OPTS}\n\n"
             "Nos itens 1; B e 2; C do texto de apoio consta a regra.")
    q = parse_questions(texto)["questions"][0]
    assert q["correct"] is None
