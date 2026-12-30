"""S-660: comentario "D e a alternativa correta" quebrava no balanceamento.

_CITA_LETRA_RE (S-575/S-599/S-611/S-623/S-635/S-648) pegava
"D e a correta"/"D e a resposta", mas nao a forma com palavra
interposta ("D e a alternativa correta", "D e a opcao certa",
"D e a letra correta", "D e a unica alternativa correta"):
buscar() embaralhava as letras e o comentario passava a
apontar para outra alternativa. Prosa sem letra ("A igualdade
e a alternativa correta...") segue balanceada.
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
            "D é a alternativa correta, conforme o trecho selecionado.",
            "D é a opção certa, conforme o trecho selecionado.",
            "D é a letra correta, conforme o trecho selecionado.",
            "D é a única correta, conforme o trecho selecionado.",
            "D é a única alternativa correta, conforme o trecho."):
        entregue = _buscar(_q("bs-s660-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "A igualdade é a alternativa correta, conforme o trecho.",
            "A igualdade é a única correta, conforme o trecho."):
        entregue = _buscar(_q("bs-s660-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-660 OK")
