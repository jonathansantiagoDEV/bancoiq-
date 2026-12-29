"""S-513: mapa SVG valido em UTF-16 (com BOM, como alguns editores
gravam) era recusado como tipo desconhecido.

detectar_tipo decodificava o SVG so como UTF-8: os bytes UTF-16
viram texto com NUL entre as letras, a raiz <svg nunca casa e o
upload de um mapa legitimo falhava. A trava de conteudo ativo tem
de valer igual sobre o texto decodificado.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo  # noqa: E402

_LIMPO = ('<?xml version="1.0" encoding="UTF-16"?>'
          '<svg xmlns="http://www.w3.org/2000/svg">'
          '<a href="#interno"><text>mapa</text></a>'
          '<circle r="1"/></svg>')


def test_svg_utf16_limpo_aceito():
    assert detectar_tipo(_LIMPO.encode("utf-16")) == "image/svg+xml"
    assert detectar_tipo(b"\xff\xfe" + _LIMPO.encode("utf-16le")) \
        == "image/svg+xml"
    assert detectar_tipo(b"\xfe\xff" + _LIMPO.encode("utf-16be")) \
        == "image/svg+xml"
    assert detectar_tipo(_LIMPO.encode("utf-8")) == "image/svg+xml"


def test_svg_utf16_ativo_recusado():
    for svg in (
        '<svg><script>alert(1)</script></svg>',
        '<svg><a href="https://evil.example/x">y</a></svg>',
        '<svg onload="alert(1)"></svg>',
    ):
        assert detectar_tipo(svg.encode("utf-16")) is None, svg


if __name__ == "__main__":
    test_svg_utf16_limpo_aceito()
    test_svg_utf16_ativo_recusado()
    print("S-513 OK")
