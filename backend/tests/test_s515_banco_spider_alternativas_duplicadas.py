"""S-515: questao do banco do Spider com alternativas duplicadas
entrava como valida.

_questao_valida conferia presenca/tipo das 5 alternativas, mas nao
que fossem distintas: duas alternativas com o mesmo texto (so
caixa/acento/pontuacao final diferentes) e o gabarito numa delas
viram questao impossivel depois do embaralhamento das letras --
o aluno marca o texto certo na letra gemea e erra. Item assim e
ignorado, padrao das geradas (_validar exige 5 textos distintos).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _q(qid, alts):
    return {
        "id": qid, "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": f"Enunciado da questao {qid}?",
        "alts": alts, "gab": "A", "comentario": "CF art. 5o.",
    }


def test_alternativas_duplicadas_nao_entregues():
    gemea = _q("bs-s515-gemea",
               {"A": "Todos são iguais perante a lei.",
                "B": "todos sao iguais perante a lei",
                "C": "x", "D": "y", "E": "z"})
    boa = _q("bs-s515-boa",
             {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"})
    assert not banco_spider._questao_valida(gemea)
    assert banco_spider._questao_valida(boa)
    banco_spider._BANCO = [gemea, boa]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r["questions"]] == ["bs-s515-boa"], r
    assert r["disponiveis"] == 1, r


if __name__ == "__main__":
    test_alternativas_duplicadas_nao_entregues()
    print("S-515 OK")
