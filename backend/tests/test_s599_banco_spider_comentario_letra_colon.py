"""S-599: comentario "Correta: D" quebrava apos o balanceamento.

_CITA_LETRA_RE (S-575) pegava "Correta a D"/"alternativa B
erra"/"gabarito e a letra D", mas nao "Correta: D",
"Resposta: D" nem "D esta correta" (formas do S-584 nas
geradas): buscar() embaralhava as letras e o comentario
passava a apontar para outra alternativa. Letra maiuscula
exigida nas formas novas -- "Correta: a igualdade..." e
prosa, nao citacao, e segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import banco_spider  # noqa: E402


def _q(id_, comentario):
    return {"id": id_, "lei": "cf88", "artigo": 5, "sufixo": "",
            "enunciado": f"Enunciado da questao {id_}?",
            "alts": {L: f"texto {L} da questao {id_}" for L in "ABCDE"},
            "gab": "D", "comentario": comentario}


def _buscar(q):
    original = banco_spider._BANCO
    try:
        banco_spider._BANCO = [q]
        r = banco_spider.buscar("cf88", "5", 1)
        assert r["entregues"] == 1, r
        return r["questions"][0]
    finally:
        banco_spider._BANCO = original


def test_comentario_citando_letra_preserva_ordem_original():
    for comentario in (
            "Correta: D, conforme o trecho selecionado.",
            "Resposta: D, conforme o trecho selecionado.",
            "D está correta, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s599-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    entregue = _buscar(_q(
        "bs-s599-sem-letra",
        "Correta: a igualdade perante a lei, conforme o trecho."))
    assert entregue["answer"] == "A", entregue
    assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-599 OK")
