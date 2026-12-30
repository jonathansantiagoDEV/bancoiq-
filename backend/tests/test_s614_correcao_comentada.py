"""S-614: cabeca de comentario "Correcao:"/"Correcao comentada:"/
"Correcao oficial:"/"Correcao da questao:" (material comentado)
nao era reconhecida -- a linha vazava grudada na alternativa E
e o comentario se perdia, embora "Comentario:"/"Resolucao
comentada:"/"Analise da questao:" ja fossem cabeca
(S-446/S-602). E a mesma cabeca; mencao no meio do enunciado
nao vira comentario."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")
_TEXTO = "a segunda opcao e a que corresponde ao enunciado do tema."


def _questao(tail):
    return parse_questions(f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_correcao_como_cabeca_de_comentario():
    for cabeca in ("Correção", "Correção comentada",
                   "Correção oficial", "Correção da questão",
                   "Correção detalhada"):
        q = _questao(f"Gabarito: B\n{cabeca}: {_TEXTO}")
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca
        assert _TEXTO in q["explanation"], cabeca


def test_mencao_no_enunciado_nao_vira_comentario():
    enunciado = ("A correção da prova sera feita pela banca em "
                 "data posterior. " + _ENUN)
    r = parse_questions(f"1. {enunciado}\n{_OPTS}\nGabarito: B")
    q = r["questions"][0]
    assert q["correct"] == "B"
    assert "correção da prova sera feita" in q["statement"]
    assert q["explanation"] == ""


if __name__ == "__main__":
    test_correcao_como_cabeca_de_comentario()
    test_mencao_no_enunciado_nao_vira_comentario()
    print("S-614 OK")
