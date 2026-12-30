"""S-672: comentario "Gabarito correto: D" quebrava no balanceamento.

_CITA_LETRA_RE (S-575/S-599/S-611/S-623/S-635/S-648/S-660)
pegava "Gabarito: D"/"Gabarito certo: D"/"Resposta: D", mas
nao o adjetivo correto apos gabarito/item ("Gabarito correto:
D", "o gabarito correto e a D") nem o rotulo com dois-pontos
("Alternativa: D", "Letra: D"): buscar() embaralhava as
letras e o comentario passava a apontar para outra. Prosa sem
letra ("Gabarito correto: a igualdade...") segue balanceada.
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
            "Gabarito correto: D, conforme o trecho selecionado.",
            "O gabarito correto é a D, conforme o trecho.",
            "Item correto: D, conforme o trecho selecionado.",
            "Alternativa: D, conforme o trecho selecionado.",
            "Letra: D, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s672-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "Gabarito correto: a igualdade perante a lei, no trecho.",
            "Alternativa: a igualdade perante a lei, no trecho."):
        entregue = _buscar(_q("bs-s672-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-672 OK")
