"""S-809: letra citada sem verbo ("(D) correta", "D correta",
"D, a correta,", "D: correta") nao era detectada: o
balanceamento trocava as letras e o comentario/explicacao
passava a apontar para outra alternativa. As formas com
verbo ("D esta correta", S-575/S-584) ja eram lidas. Prosa
com artigo ("A correta interpretacao...") segue valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import banco_spider  # noqa: E402
from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "(D) correta. O caput garante a igualdade perante a lei.",
    "D correta, pois reproduz o caput do artigo citado.",
    "D, a correta, reproduz o caput do artigo citado.",
    "D: correta, conforme o caput do artigo citado.",
    "(A) errada, pois troca o prazo previsto no caput.",
    "B errada: troca o sujeito previsto no caput do artigo.",
)


def test_explicacao_gerada_letra_sem_verbo_rejeitada():
    for explicacao in _CITAM:
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), explicacao
    for explicacao in (
            "A correta interpretacao do caput garante a igualdade.",
            "A certa aplicacao do artigo exige igualdade perante a lei.",
            "O caput garante a igualdade de todos perante a lei."):
        assert _explicacao_coerente(explicacao, _OPTS, "D"), explicacao


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s809", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_do_banco_letra_sem_verbo_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    q = _buscar("A correta interpretacao do caput garante a igualdade.")
    assert q["options"][q["answer"]] == _OPTS["D"], q
    assert set(q["options"].values()) == set(_OPTS.values()), q
