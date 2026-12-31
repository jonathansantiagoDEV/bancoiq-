"""S-773: enunciado do banco do Spider que cita a letra/posicao
da alternativa ("a alternativa D reproduz o caput", "a quarta
alternativa...") tambem so continua certo na ordem autoral: o
_balancear embaralha as letras e o enunciado passa a apontar
para outra. So o comentario era conferido (S-575/S-749).
Enunciado de prosa segue balanceado."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s773.db")

from app.services import banco_spider  # noqa: E402

_ALTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}


def _buscar(enunciado, gab="D"):
    banco_spider._BANCO = [{
        "id": "t-s773", "lei": "cf88", "artigo": 5,
        "enunciado": enunciado,
        "alts": dict(_ALTS), "gab": gab,
        "comentario": "O caput garante a igualdade perante a lei.",
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_enunciado_citando_letra_mantem_ordem_autoral():
    for enunciado, gab in (
            ("A alternativa D reproduz o caput do art. 5o; "
             "assinale-a.", "D"),
            ("A quarta alternativa reproduz o caput do art. 5o; "
             "assinale-a.", "D"),
            ("A ultima opcao reproduz o caput do art. 5o; "
             "assinale-a.", "E")):
        q = _buscar(enunciado, gab)
        assert q["answer"] == gab, (enunciado, q)
        assert q["options"] == _ALTS, (enunciado, q)


def test_enunciado_de_prosa_segue_balanceado():
    # i=0 balanceia o gabarito para a letra A
    q = _buscar("Assinale a alternativa correta sobre a "
                "igualdade perante a lei brasileira.")
    assert q["answer"] == "A", q
    assert q["options"]["A"] == _ALTS["D"], q
