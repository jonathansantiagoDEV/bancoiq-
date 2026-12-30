"""S-732: clip-path de recorte total vazava para a lei.

html_to_text descartava o trecho invisivel por display/
visibility/opacity/font-size/color/escala/filtro (S-610/
S-647/S-684/S-696/S-708/S-720, inline e classe/id), mas nao o
recorte total: clip-path:inset(100%)/inset(50%) (recorta dos
quatro lados ate sobrar nada) e circle(0) nao deixam pixel do
trecho na tela, invisivel igual. Nota ou artigo final escondido
assim entrava como texto vigente. Recorte parcial
(inset(10%), circle(50%)), clip-path:none e inline que reexibe
vencendo a classe seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s732.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_clip_path_total_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='clip-path:inset(100%)'>Art. 99. Oculto inset.</p>"
        "<p style='clip-path:inset(50%)'>Art. 98. Oculto inset50.</p>"
        "<p style='-webkit-clip-path:circle(0)'>Art. 97. Oculto circulo.</p>"
        "<p style='clip-path:circle(0% at center)'>Art. 96. Oculto centro.</p>"
        "<style>.oculta{clip-path:inset(100%)}"
        " #oculto2{clip-path:circle(0)}</style>"
        "<p class='oculta'>Art. 95. Oculto por classe.</p>"
        "<p id='oculto2'>Art. 94. Oculto por id.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96",
                   "Art. 95", "Art. 94"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_clip_path_parcial_segue_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p style='clip-path:inset(10%)'>Art. 2. Parcial.</p>"
        "<p style='clip-path:circle(50%)'>Art. 3. Circulo parcial.</p>"
        "<p style='clip-path:none'>Art. 4. Sem recorte.</p>"
        "<style>.visivel{clip-path:inset(100%)}</style>"
        "<p class='visivel' style='clip-path:none'>"
        "Art. 5. Reexibido inline.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4", "Art. 5"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_clip_path_total_nao_vaza()
    test_clip_path_parcial_segue_valendo()
    print("S-732 OK")
