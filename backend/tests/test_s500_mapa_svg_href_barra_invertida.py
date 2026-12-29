"""S-500: SVG com href de barra invertida ("\\\\host", "\\/host",
"/\\host") passava da trava de conteudo ativo dos mapas.

O navegador trata "\\" como "/" em URL: href="\\\\evil.example/x"
e protocol-relative igual a "//evil.example/x" (recusado desde o
S-313), mas a regex so procurava "//" e esquema com ":". Mapa e
imagem, nao pode carregar recurso externo.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo  # noqa: E402


def test_href_barra_invertida_recusado():
    for svg in (
        b'<svg><a href="\\\\evil.example/x"><text>x</text></a></svg>',
        b'<svg><image href="\\/evil.example/x.png"/></svg>',
        b'<svg><image href="/\\evil.example/x.png"/></svg>',
        b"<svg><use href='\\\\evil.example/x.svg#y'/></svg>",
        b'<svg><style>.a{background:url(\\\\evil.example/x)}</style></svg>',
        b'<svg><a href="//evil.example/x"><text>x</text></a></svg>',
    ):
        assert detectar_tipo(svg) is None, svg


def test_svg_limpo_segue():
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b'<a href="#interno"><text>x</text></a>'
        b'<circle r="1" fill="url(#grad)"/></svg>') == "image/svg+xml"


if __name__ == "__main__":
    test_href_barra_invertida_recusado()
    test_svg_limpo_segue()
    print("S-500 OK")
