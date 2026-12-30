"""S-635: comentario "(D) esta correta" quebrava apos o balanceamento.

_CITA_LETRA_RE (S-575/S-599/S-611/S-623) pegava "D esta correta"/
"D e a correta"/"A esta errada", mas nao a letra entre parenteses
ou fechando parenteses ("(D) esta correta", "D) esta correta"),
nem "A certa e a D" nem a lista "Erradas: A, B e C": buscar()
embaralhava as letras e o comentario passava a apontar para
outras alternativas. Prosa sem letra ("A lei esta errada...",
"A certa e a igualdade...") segue balanceada.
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
            "(D) está correta, conforme o trecho selecionado.",
            "D) está correta, conforme o trecho selecionado.",
            "A certa é a D, conforme o trecho selecionado.",
            "Erradas: A, B e C, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s635-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "A lei está errada ao prever isso, conforme o trecho.",
            "A certa é a igualdade perante a lei, conforme o trecho."):
        entregue = _buscar(_q("bs-s635-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-635 OK")
