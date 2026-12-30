"""S-597: SVG com image-set() em string carregava recurso externo.

A trava de conteudo ativo recusava url(/href/@import fora do
fragmento interno, mas image-set() aceita a URL como string
pura, sem url(): "background:image-set('https://...' 1x)"
buscava imagem fora do arquivo, inclusive como segunda opcao
apos um url(#id) interno. image-set(url(#id)...) interno e
SVG comum seguem aceitos.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_image_set_string_externa_recusado():
    for dados in (
            b'<svg xmlns="http://www.w3.org/2000/svg"><style>'
            b'.a{background:image-set("https://evil.example/x.png" 1x)}'
            b'</style><rect class="a"/></svg>' + b" " * 20,
            b"<svg><style>.a{background:-webkit-image-set("
            b"url(#g) 1x, 'https://evil.example/x.png' 2x)}</style>"
            b"<rect/></svg>" + b" " * 20,
            b'<svg><rect style="background:image-set('
            b"'externo.png' 1x)\"/></svg>" + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_image_set_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b"<svg><style>.a{background:image-set(url(#g) 1x)}</style>"
        b"<rect/></svg>" + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_image_set_string_externa_recusado()
    test_image_set_interno_e_svg_comum_aceitos()
    print("S-597 OK")
