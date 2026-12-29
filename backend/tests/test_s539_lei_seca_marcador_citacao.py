"""S-539: marcador de completude casava citacao cruzada.

S-243/S-514 exigiram fronteira depois do marcador, mas ele
casava em qualquer posicao: copia cortada cujo texto so
MENCIONA o artigo final ("conforme o Art. 119 desta Lei",
no meio de outro artigo) passava como completa e nunca
baixava de novo. Marcador de artigo e cabecalho do artigo
final: so vale no inicio de linha (formato do texto
processado, um paragrafo logico por linha). Marcador que
nao e artigo ("declaracao interpretativa...") segue como
trecho, onde quer que esteja no paragrafo final.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s539.db")

from app.services.lei_seca import marker_present  # noqa: E402


def test_marcador_so_em_citacao_nao_completa():
    cortada = ("Art. 1. Texto inicial conforme o Art. 119 desta Lei.\n"
               "Art. 2. Texto seguinte, copia cortada aqui.")
    assert not marker_present("Art. 119", cortada)
    assert not marker_present(
        "Art. 137. Os saldos financeiros",
        "Art. 24. Recursos de que trata o Art. 137. Os saldos "
        "financeiros serao transferidos.\nArt. 25. Segue cortado.")
    assert not marker_present("Artigo XXX",
                              "Artigo I\nMenciona o Artigo XXX no texto.")


def test_marcador_cabecalho_segue_valendo():
    assert marker_present("Art. 119",
                          "Art. 118. Texto.\nArt. 119. Esta Lei entra em vigor.")
    assert marker_present("Art. 25", "Art. 25. Texto final da lei.")
    # marcador partido em duas linhas do texto guardado segue
    assert marker_present(
        "Art. 137. Os saldos financeiros",
        "Art. 137. Os saldos\nfinanceiros dos recursos transferidos.")
    # marcador que nao e artigo: trecho do paragrafo final
    assert marker_present(
        "declaração interpretativa sobre os artigos 43 e 48",
        "O Governo faz declaração interpretativa sobre os "
        "artigos 43 e 48 da Convencao.")


if __name__ == "__main__":
    test_marcador_so_em_citacao_nao_completa()
    test_marcador_cabecalho_segue_valendo()
    print("S-539 OK")
