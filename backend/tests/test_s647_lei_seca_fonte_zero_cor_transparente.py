"""S-647: texto com font-size:0/color:transparent vazava p/ a lei.

html_to_text descartava oculto por display/visibility/opacity/
hidden/details fechado (S-563/S-610/S-622/S-634), mas nao o
trecho invisivel por fonte de tamanho zero nem por cor
transparente (inline, classe ou id da folha <style>): nota ou
artigo final escondido assim entrava como texto vigente -- e
ainda fazia o marcador de lei completa valer. Inline que
reexibe (fonte/cor normais) vence a classe, igual a opacidade;
fonte/cor parciais seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_fonte_zero_e_cor_transparente_nao_vazam():
    texto = html_to_text(
        "<html><head><style>"
        ".zero{font-size:0}.transp{color:transparent}"
        "#oculto{font-size:0px}"
        "</style></head><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='font-size:0'>Art. 99. Nota fonte zero inline.</p>"
        "<p style='font-size: 0.0em'>Art. 98. Nota fonte zero em.</p>"
        "<p style='color:transparent'>Art. 97. Nota transparente.</p>"
        "<p style='color:rgba(0,0,0,0)'>Art. 96. Nota rgba zero.</p>"
        "<p class='zero'>Art. 95. Nota classe fonte zero.</p>"
        "<p class='transp'>Art. 94. Nota classe transparente.</p>"
        "<p id='oculto'>Art. 93. Nota id fonte zero.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97", "Art. 96",
                   "Art. 95", "Art. 94", "Art. 93"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_visivel_e_inline_que_reexibe_seguem_valendo():
    texto = html_to_text(
        "<html><head><style>.zero{font-size:0}"
        ".transp{color:transparent}</style></head><body>"
        "<p style='font-size:12px;color:#000'>Art. 2. Visivel.</p>"
        "<p style='font-size:0.5em'>Art. 3. Fonte parcial fica.</p>"
        "<p class='zero' style='font-size:12px'>Art. 4. Reexibido.</p>"
        "<p class='transp' style='color:#111'>Art. 5. Reexibido.</p>"
        "</body></html>")
    for visivel in ("Art. 2", "Art. 3", "Art. 4", "Art. 5"):
        assert visivel in texto, texto


if __name__ == "__main__":
    test_fonte_zero_e_cor_transparente_nao_vazam()
    test_visivel_e_inline_que_reexibe_seguem_valendo()
    print("S-647 OK")
