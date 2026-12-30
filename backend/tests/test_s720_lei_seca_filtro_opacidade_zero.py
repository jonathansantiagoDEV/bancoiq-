"""S-720: filtro de opacidade zero vazava para a lei.

html_to_text descartava o trecho invisivel por opacity:0/
font-size:0/color transparente/escala zero (S-610/S-647/
S-684/S-696/S-708, inline e classe/id), mas nao o filtro:
filter:opacity(0) (e -webkit-filter) renderiza o trecho
totalmente transparente, invisivel igual. Nota ou artigo
final escondido assim entrava como texto vigente. Filtro
parcial (opacity(0.5)), filter:none, backdrop-filter (so
afeta o fundo, o texto segue visivel) e inline que reexibe
vencendo a classe seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s720.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_filtro_opacidade_zero_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='filter:opacity(0)'>Art. 99. Oculto filtro.</p>"
        "<p style='filter:opacity(0%)'>Art. 98. Oculto pct.</p>"
        "<p style='-webkit-filter:opacity(.0)'>Art. 97. Oculto webkit.</p>"
        "<p style='filter:blur(2px) opacity(0.0)'>Art. 96. Oculto cadeia.</p>"
        "<style>.oculta{filter:opacity(0)}"
        " #oculto2{-webkit-filter:opacity(0)}</style>"
        "<p class='oculta'>Art. 95. Oculto por classe.</p>"
        "<p id='oculto2'>Art. 94. Oculto por id.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96",
                   "Art. 95", "Art. 94"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_filtro_visivel_segue_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p style='filter:opacity(0.5)'>Art. 2. Parcial.</p>"
        "<p style='filter:none'>Art. 3. Sem filtro.</p>"
        "<p style='backdrop-filter:opacity(0)'>Art. 4. So fundo.</p>"
        "<style>.visivel{filter:opacity(0)}</style>"
        "<p class='visivel' style='filter:opacity(1)'>"
        "Art. 5. Reexibido inline.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4", "Art. 5"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_filtro_opacidade_zero_nao_vaza()
    test_filtro_visivel_segue_valendo()
    print("S-720 OK")
