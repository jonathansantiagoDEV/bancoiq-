"""S-514: marcador de completude casava artigo com sufixo.

S-243 exigiu fronteira depois do marcador ("Art. 25" nao casa
"Art. 250"), mas o hifen do sufixo passava: copia cortada so com
"Art. 25-A" (ou "Art. 4o-A") satisfazia o marcador "Art. 25"/"Art. 4"
e a lei incompleta era guardada como completa. Marcador terminando
em digito nao casa "-letra"; "Revogam-se" (termina em letra) segue.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.lei_seca import marker_present  # noqa: E402


def test_marcador_nao_casa_sufixo():
    assert not marker_present("Art. 25", "Art. 25-A. Texto do sufixo.")
    assert not marker_present("Art. 4", "Art. 4º-A. Texto do sufixo.")
    assert not marker_present("Art. 10", "Art. 10-AB. Texto do sufixo.")
    assert not marker_present("Art. 25", "Art. 250. Outro artigo.")


def test_marcador_legitimo_segue():
    assert marker_present("Art. 25", "Art. 25. Texto final da lei.")
    assert marker_present("Art. 4", "Art. 4º. Texto final da lei.")
    assert marker_present("Art. 149. Revogam",
                          "Art. 149. Revogam-se as disposicoes.")
    assert marker_present("Art. 267. Revogam-se",
                          "Art. 267 . Revogam-se as disposicoes.")


if __name__ == "__main__":
    test_marcador_nao_casa_sufixo()
    test_marcador_legitimo_segue()
    print("S-514 OK")
