"""S-505: cabeca "#1" (sem espaco apos o #, material colado de
chat/plataforma) nao era questao: "#1 enunciado" fundia tudo
numa questao sem numero/gabarito e "#1."/"#1 -" sumiam, embora
"# 1" (titulo markdown) e "Questao #1" ja valessem (S-405/S-469).
Hashtag sem numero ("#concurso") continua texto comum."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_hash_numero_abre_questao():
    for cabeca1, cabeca2 in (("#1", "#2"), ("#1.", "#2."), ("#1 -", "#2 -")):
        texto = (f"{cabeca1} {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
                 f"{cabeca2} {_ENUN}\n{_OPTS}\nGabarito: D")
        r = parse_questions(texto)
        assert r["found"] == 2, cabeca1
        assert [q["number"] for q in r["questions"]] == [1, 2], cabeca1
        assert [q["correct"] for q in r["questions"]] == ["C", "D"], cabeca1
        for q in r["questions"]:
            assert q["statement"] == _ENUN, cabeca1
            assert q["options"]["E"] == "quinta opcao", cabeca1


def test_hash_numero_sozinho_na_linha_e_hashtag_texto():
    texto = (f"#1\n{_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"#2\n{_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    q = parse_questions(
        f"1. {_ENUN}\n{_OPTS}\n#concurso\nGabarito: C")["questions"][0]
    assert q["correct"] == "C"
