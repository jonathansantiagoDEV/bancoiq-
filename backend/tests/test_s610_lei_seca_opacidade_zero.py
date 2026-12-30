"""S-610: trecho com opacity:0 vazava para a lei.

html_to_text descartava display:none/visibility:hidden
(inline, classe e id -- S-563/S-598), mas nao opacity:0:
nota invisivel na pagina (inline, .classe ou #id na folha
<style>) entrava como texto vigente. Opacidade parcial,
classe/id sem regra e inline que volta a exibir (opacity:1)
seguem valendo, igual ao display.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s610.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_opacidade_zero_nao_vaza():
    texto = html_to_text(
        "<html><head><style>"
        ".fantasma{opacity:0}"
        "#nota{opacity:0.0}"
        "</style></head><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p class='fantasma'>Art. 99. Nota invisivel da pagina.</p>"
        "<p id='nota'>Art. 98. Trecho transparente.</p>"
        "<p style='opacity:0'>Art. 97. Inline invisivel.</p>"
        "<p style='opacity:.0%'>Art. 96. Percentual zero.</p>"
        "</body></html>")
    assert "Art. 99" not in texto, texto
    assert "Art. 98" not in texto, texto
    assert "Art. 97" not in texto, texto
    assert "Art. 96" not in texto, texto
    assert "Art. 1" in texto, texto


def test_opacidade_parcial_e_inline_que_reexibe_ficam():
    texto = html_to_text(
        "<html><head><style>.fantasma{opacity:0}</style></head>"
        "<body>"
        "<p style='opacity:0.5'>Art. 1. Meio visivel segue.</p>"
        "<p class='sem-regra'>Art. 2. Classe sem regra segue.</p>"
        "<p class='fantasma' style='opacity:1'>"
        "Art. 3. Inline reexibe o trecho.</p>"
        "</body></html>")
    assert "Art. 1" in texto, texto
    assert "Art. 2" in texto, texto
    assert "Art. 3" in texto, texto


if __name__ == "__main__":
    test_opacidade_zero_nao_vaza()
    test_opacidade_parcial_e_inline_que_reexibe_ficam()
    print("S-610 OK")
