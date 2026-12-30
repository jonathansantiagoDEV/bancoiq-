"""S-695: SVG com <animate attributeName="src"> carregava fora.

A trava de conteudo ativo recusava href/src/ping/srcset/
attributionsrc externos literais (S-538/S-633/S-646/S-658/
S-683) e <set>/<animate attributeName="on.../href"> (S-410),
mas nao a animacao SMIL dos outros atributos que carregam
recurso: attributeName="src"/"srcset"/"ping"/"attributionsrc"
instala o endereco externo no elemento (values/to) sem
atributo literal nenhum, mesmo com o href interno ("#g").
Animacao de atributo comum (r/opacity) e SVG comum seguem
aceitos.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s695.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_animate_atributo_externo_recusado():
    for dados in (
            b'<svg><image href="#g">'
            b'<animate attributeName="src" '
            b'values="https://evil.example/x.png"/></image>'
            b'<rect/></svg>' + b" " * 20,
            b"<svg><image href='#g'>"
            b"<set attributeName='srcset' "
            b"to='https://evil.example/x.png 1x'/></image>"
            b"<rect/></svg>" + b" " * 20,
            b'<svg><a href="#x">'
            b'<animate attributeName="ping" '
            b'values="https://evil.example/reg"/></a>'
            b'<rect/></svg>' + b" " * 20,
            b'<svg><a href="#x">'
            b'<animate attributeName="attributionsrc" '
            b'values="https://evil.example/reg"/></a>'
            b'<rect/></svg>' + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_animate_comum_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><circle r="1">'
        b'<animate attributeName="r" values="1;2"/></circle></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_animate_atributo_externo_recusado()
    test_animate_comum_e_svg_comum_aceitos()
    print("S-695 OK")
