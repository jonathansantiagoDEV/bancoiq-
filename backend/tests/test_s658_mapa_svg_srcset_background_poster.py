"""S-658: SVG com srcset/background/poster externo carregava fora.

A trava de conteudo ativo recusava href/src/ping/url externos
(S-313/S-538/S-633/S-646), mas nao os outros atributos que
carregam imagem: srcset/imagesrcset (inclusive como 2o
candidato da lista, apos um fragmento interno), background
(<table background="https://...">) e poster. So fragmento
interno e SVG comum seguem aceitos, igual ao href/src.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_srcset_background_poster_externos_recusados():
    for dados in (
            b'<svg><image srcset="https://evil.example/x.png 1x"/>'
            b'<rect/></svg>' + b" " * 20,
            b"<svg><image imagesrcset='outro.png 2x'/>"
            b"<rect/></svg>" + b" " * 20,
            b'<svg><image srcset="#g 1x, https://evil.example/x.png 2x"/>'
            b'<rect/></svg>' + b" " * 20,
            b'<svg><table background="https://evil.example/x.png">'
            b'<tr><td>x</td></tr></table><rect/></svg>'
            + b" " * 20,
            b"<svg><image poster='capa.png'/><rect/></svg>"
            + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_fragmento_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><image srcset="#g 1x"/><rect/></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg><table background="#g"><tr><td>x</td></tr>'
        b'</table><rect/></svg>' + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_srcset_background_poster_externos_recusados()
    test_fragmento_interno_e_svg_comum_aceitos()
    print("S-658 OK")
