"""S-609: SVG com image()/cross-fade() em string carregava externo.

A trava de conteudo ativo recusava url(/href/@import e, desde
o S-597, image-set() com string, mas as outras funcoes CSS de
imagem aceitam a URL como string pura, sem url():
background:image("https://...") e cross-fade(url(#g) 50%,
'externo.png') buscavam imagem fora do arquivo. image()/
cross-fade() so com fragmento interno e SVG comum seguem
aceitos.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s609.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_image_e_cross_fade_string_externa_recusados():
    for dados in (
            b'<svg xmlns="http://www.w3.org/2000/svg"><style>'
            b'.a{background:image("https://evil.example/x.png")}'
            b'</style><rect class="a"/></svg>' + b" " * 20,
            b"<svg><style>.a{background:cross-fade("
            b"url(#g) 50%, 'externo.png')}</style>"
            b"<rect/></svg>" + b" " * 20,
            b"<svg><style>.a{background:-webkit-cross-fade("
            b"'externo.png' 50%, url(#g))}</style>"
            b"<rect/></svg>" + b" " * 20,
            b'<svg><rect style="background:image('
            b"'externo.png')\"/></svg>" + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_image_e_cross_fade_internos_e_svg_comum_aceitos():
    assert detectar_tipo(
        b"<svg><style>.a{background:image(url(#g))}</style>"
        b"<rect/></svg>" + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b"<svg><style>.a{background:cross-fade("
        b"url(#a) 50%, url(#b))}</style>"
        b"<rect/></svg>" + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_image_e_cross_fade_string_externa_recusados()
    test_image_e_cross_fade_internos_e_svg_comum_aceitos()
    print("S-609 OK")
