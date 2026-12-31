"""S-749: comentario do banco do Spider que cita a POSICAO da
alternativa ("a quarta alternativa reproduz o caput", "a ultima
opcao", "4a alternativa") tambem so continua certo na ordem
autoral: o _balancear embaralha as letras e a posicao passa a
ser outra. So a letra era detectada (S-575 em diante). Prosa
sem posicao de alternativa segue balanceada."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import banco_spider  # noqa: E402

_ALTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}


def _buscar(comentario, gab="D"):
    banco_spider._BANCO = [{
        "id": "t-s749", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_ALTS), "gab": gab, "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_posicao_ordinal_mantem_ordem_autoral():
    for comentario, gab in (
            ("A quarta alternativa reproduz o caput do art. 5o, "
             "sem trocar o sujeito da norma.", "D"),
            ("A 4\u00aa alternativa reproduz o caput do art. 5o.", "D"),
            ("A ultima opcao reproduz o caput do art. 5o.", "E"),
            ("O quarto item reproduz o caput do art. 5o.", "D")):
        q = _buscar(comentario, gab)
        assert q["answer"] == gab, (comentario, q)
        assert q["options"] == _ALTS, (comentario, q)


def test_prosa_sem_posicao_segue_balanceada():
    # i=0 balanceia o gabarito para a letra A
    q = _buscar("O caput do art. 5o garante a igualdade de todos "
                "perante a lei, sem distincao de qualquer natureza.")
    assert q["answer"] == "A", q
    assert q["options"]["A"] == _ALTS["D"], q
    # ordinal de outra coisa (hipotese do artigo) nao e posicao
    q = _buscar("A quarta hipotese do art. 5o trata da igualdade "
                "formal perante a lei brasileira vigente.")
    assert q["answer"] == "A", q
