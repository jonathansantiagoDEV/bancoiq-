"""S-708: escala zero vazava para a lei.

html_to_text descartava o trecho invisivel por opacity:0/
font-size:0/color transparente (S-610/S-647/S-684/S-696,
inline e classe/id), mas nao a escala zero: transform:
scale(0)/scaleX(0)/scaleY(0) e a propriedade scale:0
renderizam o trecho com tamanho zero, invisivel igual.
Nota ou artigo final escondido assim entrava como texto
vigente. Escala parcial (scale(0.5)), scale(1) e texto
comum seguem valendo; inline que reexibe vence a classe.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s708.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_escala_zero_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='transform:scale(0)'>Art. 99. Oculto scale.</p>"
        "<p style='transform:scaleX(0)'>Art. 98. Oculto scaleX.</p>"
        "<p style='transform:scaleY(0.0)'>Art. 97. Oculto scaleY.</p>"
        "<p style='scale:0'>Art. 96. Oculto scale solto.</p>"
        "<style>.oculta{transform:scale(0)}"
        " #oculto2{scale:0}</style>"
        "<p class='oculta'>Art. 95. Oculto por classe.</p>"
        "<p id='oculto2'>Art. 94. Oculto por id.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96",
                   "Art. 95", "Art. 94"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_escala_visivel_segue_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p style='transform:scale(0.5)'>Art. 2. Parcial.</p>"
        "<p style='transform:scale(1)'>Art. 3. Normal.</p>"
        "<p style='scale:0.5'>Art. 4. Solto parcial.</p>"
        "<style>.visivel{transform:scale(0)}</style>"
        "<p class='visivel' style='transform:scale(1)'>"
        "Art. 5. Reexibido inline.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4", "Art. 5"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_escala_zero_nao_vaza()
    test_escala_visivel_segue_valendo()
    print("S-708 OK")
