"""S-709: comentario "(D) e a resposta"/"Verdadeira e D" quebrava.

_CITA_LETRA_RE (S-575/S-623/S-635/S-648/S-660/S-685/S-697)
pegava "(D) esta correta"/"D e a resposta"/"Errada e A",
mas nao a letra entre/fechando parenteses com resposta/
gabarito ("(D) e a resposta", "D) e o gabarito"), a forma
com palavra interposta e falsa/verdadeira ("A, portanto,
e falsa", "D, logo, e a verdadeira") nem o rotulo invertido
com verdadeira/certo ("Verdadeira e D", "Certo e D"):
buscar() embaralhava as letras e o comentario passava a
apontar para outras alternativas. Prosa sem letra
("Verdadeira e a igualdade...", "Certo e o entendimento...")
segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s709.db")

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
            "(D) é a resposta, conforme o trecho selecionado.",
            "D) é o gabarito, conforme o trecho selecionado.",
            "A, portanto, é falsa, conforme o trecho selecionado.",
            "D, logo, é a verdadeira, conforme o trecho selecionado.",
            "Verdadeira é D, conforme o trecho selecionado.",
            "Certo é D, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s709-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "Verdadeira é a igualdade perante a lei, conforme o trecho.",
            "Certo é o entendimento firmado no trecho selecionado."):
        entregue = _buscar(_q("bs-s709-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-709 OK")
