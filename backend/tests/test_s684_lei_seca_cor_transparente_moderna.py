"""S-684: cor transparente em sintaxe moderna vazava para a lei.

html_to_text descartava o trecho invisivel por
color:transparent/rgba com alfa zero (S-647, inline e
classe/id), mas nao as outras grafias do mesmo alfa zero:
rgb()/hsl() com barra ("rgb(0 0 0 / 0)", "hsl(0 0% 0% / 0%)"),
rgb()/hsl() com virgula e alfa ("rgb(0,0,0,0)",
"hsla(0,0%,0%,0)") e hex com alfa ("#0000", "#ff000000").
Nota ou artigo final escondido assim entrava como texto
vigente -- e ainda fazia o marcador de lei completa valer.
Alfa parcial ("rgb(0 0 0 / 0.5)", "#0008"), fundo transparente
(background-color) e texto comum seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_cor_transparente_moderna_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='color:rgb(0 0 0 / 0)'>Art. 99. Oculto rgb.</p>"
        "<p style='color:hsl(0 0% 0% / 0%)'>Art. 98. Oculto hsl.</p>"
        "<p style='color:#0000'>Art. 97. Oculto hex curto.</p>"
        "<p style='color:#ff000000'>Art. 96. Oculto hex longo.</p>"
        "<p style='color:rgb(0,0,0,0)'>Art. 95. Oculto rgb virgula.</p>"
        "<p style='color:hsla(0,0%,0%,0)'>Art. 94. Oculto hsla.</p>"
        "<style>.oculta{color:rgb(0 0 0 / 0)}"
        " #oculto2{color:#0000}</style>"
        "<p class='oculta'>Art. 93. Oculto por classe.</p>"
        "<p id='oculto2'>Art. 92. Oculto por id.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96",
                   "Art. 95", "Art. 94", "Art. 93", "Art. 92"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_alfa_parcial_e_fundo_seguem_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p style='color:rgb(0 0 0 / 0.5)'>Art. 2. Parcial.</p>"
        "<p style='color:#0008'>Art. 3. Hex parcial.</p>"
        "<p style='color:hsl(0,0%,0%)'>Art. 4. Preto comum.</p>"
        "<p style='background-color:rgb(0 0 0 / 0)'>"
        "Art. 5. Fundo transparente.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4", "Art. 5"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_cor_transparente_moderna_nao_vaza()
    test_alfa_parcial_e_fundo_seguem_valendo()
    print("S-684 OK")
