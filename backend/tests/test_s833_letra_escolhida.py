"""S-833: letra citada como escolhida ("D e a escolhida",
"A escolha recai sobre a D", "Fico com a D", "Vou de D")
nao era detectada: o balanceamento trocava as letras e o
comentario/explicacao passava a apontar para outra
alternativa. As formas de marcar (S-821) ja eram lidas.
Prosa com o mesmo verbo ("Fico com a igualdade...") segue
valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services import banco_spider  # noqa: E402
from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "D e a escolhida, pois reproduz o caput do artigo citado.",
    "A escolha recai sobre a D, conforme o caput citado.",
    "O gabarito recai na D, pelo caput do artigo citado.",
    "Fico com a D, pois reproduz o caput do artigo citado.",
    "Vou de D, conforme o caput do artigo citado aqui.",
    "Vou com a D: e a que reproduz o caput do artigo.",
)

_PROSA = (
    "Fico com a igualdade como fundamento do caput do artigo.",
    "A escolha recai sobre o prazo previsto no caput citado.",
    "O caput garante a igualdade de todos perante a lei.",
)


def test_explicacao_gerada_letra_escolhida_rejeitada():
    for explicacao in _CITAM:
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), explicacao
    for explicacao in _PROSA:
        assert _explicacao_coerente(explicacao, _OPTS, "D"), explicacao


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s833", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_do_banco_letra_escolhida_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    q = _buscar(_PROSA[0])
    assert q["options"][q["answer"]] == _OPTS["D"], q
    assert set(q["options"].values()) == set(_OPTS.values()), q
