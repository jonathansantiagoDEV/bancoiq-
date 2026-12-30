"""S-696: -webkit-text-fill-color transparente vazava para a lei.

html_to_text descartava o trecho invisivel por
color:transparent/rgba com alfa zero (S-647/S-684, inline e
classe/id), mas nao o -webkit-text-fill-color: a cor de
preenchimento do texto vence o color no navegador, entao
"color:#000;-webkit-text-fill-color:transparent" (ou alfa
zero) e invisivel igual -- e o lookbehind do regex de cor
ainda impedia o "color" de text-fill-color de casar. Nota ou
artigo final escondido assim entrava como texto vigente.
Alfa parcial, text-fill-color visivel e texto comum seguem
valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s696.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_text_fill_transparente_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='color:#000;"
        "-webkit-text-fill-color:transparent'>"
        "Art. 99. Oculto fill.</p>"
        "<p style='-webkit-text-fill-color:rgba(0,0,0,0)'>"
        "Art. 98. Oculto fill alfa.</p>"
        "<style>.oculta{-webkit-text-fill-color:transparent}"
        " #oculto2{-webkit-text-fill-color:#0000}</style>"
        "<p class='oculta'>Art. 97. Oculto por classe.</p>"
        "<p id='oculto2'>Art. 96. Oculto por id.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_text_fill_visivel_segue_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p style='-webkit-text-fill-color:rgba(0,0,0,0.5)'>"
        "Art. 2. Parcial.</p>"
        "<p style='-webkit-text-fill-color:#000'>"
        "Art. 3. Preto comum.</p>"
        "<style>.visivel{-webkit-text-fill-color:transparent}</style>"
        "<p class='visivel' "
        "style='-webkit-text-fill-color:#000'>"
        "Art. 4. Reexibido inline.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_text_fill_transparente_nao_vaza()
    test_text_fill_visivel_segue_valendo()
    print("S-696 OK")
