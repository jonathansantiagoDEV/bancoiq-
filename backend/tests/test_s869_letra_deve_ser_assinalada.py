"""S-869: letra citada como a que deve ser assinalada
("D deve ser assinalada", "a alternativa assinalada deve
ser a D", "D e a alternativa que deve ser assinalada",
"Assinala-se a D") nao era detectada no banco do Spider: o
balanceamento trocava as letras e o comentario passava a
apontar para outra alternativa. O verbo direto ("Assinale
a D", S-821) ja era lido. Prosa sem letra ("a alternativa
assinalada pelo aluno...") segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services import banco_spider  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "D deve ser assinalada, pois reproduz o caput do artigo.",
    "A alternativa assinalada deve ser a D neste caso concreto.",
    "D é a alternativa que deve ser assinalada pelo candidato.",
    "Assinala-se a D, que reproduz o caput do artigo citado.",
    "O item assinalado deve ser o D neste caso concreto aqui.",
)

_PROSA = (
    "A alternativa assinalada pelo aluno foi anulada depois.",
    "O caput garante a igualdade de todos perante a lei.",
    "A igualdade deve ser assinalada como principio da regra.",
)


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s869", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_letra_assinalada_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    for comentario in _PROSA:
        q = _buscar(comentario)
        assert q["options"][q["answer"]] == _OPTS["D"], q
        assert set(q["options"].values()) == set(_OPTS.values()), q
