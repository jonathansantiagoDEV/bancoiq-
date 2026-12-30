"""S-621: SVG com escape CSS no nome da funcao carregava externo.

A trava de conteudo ativo recusava url(/@import/image-set()
literais (S-597/S-609), mas o CSS decodifica escape no nome:
"background:\\75rl(https://...)", "@\\69mport 'https://...'"
e "image-\\73 et('https://...' 1x)" sao url()/@import/
image-set() para o navegador e buscavam recurso fora do
arquivo. Escape apontando para fragmento interno, escape em
seletor de classe e SVG comum seguem aceitos -- a trava
decodifica e confere, nao proibe a barra invertida em si.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s611.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_escape_css_externo_recusado():
    for dados in (
            b"<svg><style>.a{background:"
            b"\\75rl(https://evil.example/x.png)}</style>"
            b"<rect/></svg>" + b" " * 20,
            b"<svg><style>@\\69mport "
            b"'https://evil.example/x.css';</style>"
            b"<rect/></svg>" + b" " * 20,
            b"<svg><style>.a{background:image-\\73 et("
            b"'https://evil.example/x.png' 1x)}</style>"
            b"<rect/></svg>" + b" " * 20,
            b"<svg><rect style=\"background:"
            b"\\75rl('externo.png')\"/></svg>" + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_escape_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b"<svg><style>.a{background:\\75rl(#g)}</style>"
        b"<rect/></svg>" + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b"<svg><style>.a\\:b{fill:red}</style>"
        b"<rect/></svg>" + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_escape_css_externo_recusado()
    test_escape_interno_e_svg_comum_aceitos()
    print("S-621 OK")
