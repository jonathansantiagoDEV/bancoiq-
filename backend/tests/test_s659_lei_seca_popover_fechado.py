"""S-659: texto em popover fechado vazava para a lei.

html_to_text descartava o conteudo que o navegador nao mostra
por estado em <details>/<dialog> fechados (S-634), mas nao o
elemento com atributo popover (auto/manual/hint): sem
showPopover ele nasce oculto, igual ao dialog sem open. Nota
ou artigo final escondido assim entrava como texto vigente --
e ainda fazia o marcador de lei completa valer. Popover com
display inline que reexibe e texto comum seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_popover_fechado_nao_vaza():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<div popover><p>Art. 99. Nota no popover automatico.</p></div>"
        "<div popover='manual'><p>Art. 98. Nota manual.</p></div>"
        "<p popover='hint'>Art. 97. Nota hint.</p>"
        "</body></html>")
    for oculto in ("Art. 99", "Art. 98", "Art. 97"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto


def test_visivel_e_inline_que_reexibe_seguem_valendo():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 2. Texto comum visivel.</p>"
        "<div popover style='display:block'>"
        "<p>Art. 3. Reexibido por display inline.</p></div>"
        "</body></html>")
    assert "Art. 2" in texto, texto
    assert "Art. 3" in texto, texto


if __name__ == "__main__":
    test_popover_fechado_nao_vaza()
    test_visivel_e_inline_que_reexibe_seguem_valendo()
    print("S-659 OK")
