"""S-574: marcador so no sumario/cabecalho pelado provava completude.

S-539 exigiu o marcador de artigo no inicio de linha, mas a
linha do sumario ("Art. 119 .......... 45", antes do corpo) e
o cabecalho pelado no fim de copia cortada ("Art. 119" sem o
texto do artigo) tambem comecam a linha: a copia incompleta
passava como completa e nunca baixava de novo. Marcador vale
com o corpo do artigo depois dele; sumario + corpo completo
segue valendo pelo corpo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s574.db")

from app.services.lei_seca import marker_present  # noqa: E402


def test_marcador_so_sumario_ou_cabecalho_nao_completa():
    # sumario no inicio, corpo cortado bem antes do artigo final
    cortada = ("SUMARIO\nArt. 1 .......... 3\nArt. 119 .......... 45\n"
               "Art. 1. Texto inicial da lei.\n"
               "Art. 2. Texto seguinte, copia cortada aqui.")
    assert not marker_present("Art. 119", cortada)
    # cabecalho do artigo final sem texto nenhum depois
    assert not marker_present(
        "Art. 119", "Art. 118. Texto.\nArt. 119")
    assert not marker_present(
        "Art. 119", "Art. 118. Texto.\nArt. 119.")
    assert not marker_present(
        "Art. 149. Revogam", "Art. 148. Texto.\nArt. 149. Revogam")


def test_marcador_com_corpo_segue_valendo():
    assert marker_present(
        "Art. 119",
        "Art. 119 .......... 45\n"
        "Art. 118. Texto.\nArt. 119. Esta Lei entra em vigor.")
    # cabecalho pelado com o texto na linha seguinte (DUDH)
    assert marker_present("Artigo XXX", "Artigo XXX\nToda pessoa")
    assert marker_present(
        "Art. 149. Revogam",
        "Art. 149. Revogam-se as disposicoes em contrario.")


if __name__ == "__main__":
    test_marcador_so_sumario_ou_cabecalho_nao_completa()
    test_marcador_com_corpo_segue_valendo()
    print("S-574 OK")
