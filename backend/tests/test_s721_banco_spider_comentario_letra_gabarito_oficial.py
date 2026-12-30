"""S-721: comentario "Gabarito oficial: D" quebrava a ordem.

_CITA_LETRA_RE (S-575/S-599/S-648/S-709) pegava "Gabarito: D",
"Resposta: D" e "(D) e a resposta", mas nao o rotulo com
qualificador entre o substantivo e a letra ("Gabarito oficial:
D", "Resposta oficial: D", "Gabarito definitivo: D", "Resposta
definitiva: D", "Resposta final e D", "Gabarito oficial e a
D"): buscar() embaralhava as letras e o comentario passava a
apontar para outra alternativa. Prosa sem letra ("Gabarito
oficial: a igualdade...", "Resposta oficial sera publicada...")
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
            "Gabarito oficial: D, conforme o trecho selecionado.",
            "Resposta oficial: D, conforme o trecho selecionado.",
            "Gabarito definitivo: D, conforme o trecho selecionado.",
            "Resposta definitiva: D, conforme o trecho selecionado.",
            "Resposta final é D, conforme o trecho selecionado.",
            "Gabarito oficial é a D, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s721-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "Gabarito oficial: a igualdade perante a lei, conforme o trecho.",
            "Resposta oficial será publicada pela banca após o certame.",
            "Resposta final é a igualdade perante a lei, conforme o trecho."):
        entregue = _buscar(_q("bs-s721-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-721 OK")
