"""S-602: cabeca de comentario "Analise:"/"Analise da questao:"/
"Analise das alternativas:" (material comentado) nao era
reconhecida -- a linha vazava grudada na alternativa E e o
comentario se perdia, embora "Comentario:"/"Resolucao
comentada:"/"Explicacao detalhada:" ja fossem cabeca
(S-446/S-543/S-588). E a mesma cabeca; mencao no meio do
enunciado nao vira comentario."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")
_COMENTARIO = "a segunda opcao segue o art. 5o da lei do caso."


def _questao(tail):
    return parse_questions(
        f"1. {_ENUN}\n{_OPTS}\nGabarito: B\n{tail}")["questions"][0]


def test_analise_vira_explicacao():
    for cabeca in ("Análise", "Análise da questão",
                   "Análise das alternativas", "Análise do gabarito",
                   "Análise da banca"):
        q = _questao(f"{cabeca}: {_COMENTARIO}")
        assert q["correct"] == "B", cabeca
        assert q["options"]["E"] == "quinta opcao", cabeca
        assert q["explanation"] == _COMENTARIO, cabeca


def test_mencao_no_enunciado_nao_vira_comentario():
    enunciado = ("A análise da questão consta do texto "
                 "apresentado ao candidato. " + _ENUN)
    r = parse_questions(f"1. {enunciado}\n{_OPTS}\nGabarito: B")
    q = r["questions"][0]
    assert q["correct"] == "B"
    assert "análise da questão consta" in q["statement"]
    assert q["explanation"] == ""


if __name__ == "__main__":
    test_analise_vira_explicacao()
    test_mencao_no_enunciado_nao_vira_comentario()
    print("S-602 OK")
