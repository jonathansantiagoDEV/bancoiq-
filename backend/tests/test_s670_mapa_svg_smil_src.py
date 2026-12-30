"""S-670: SVG com SMIL instalando src/srcset externo passava.

A trava recusava src/srcset/poster/background/ping literais
(S-633/S-646/S-658) e <set>/<animate attributeName="on.../
href"> (S-410), mas nao o SMIL que instala justamente esses
atributos de recurso ("<set attributeName='src' to='https://
...'>"): sem atributo literal, o recurso externo carregava
igual. Animacao comum (opacity/r/fill) segue aceita.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_smil_instalando_recurso_externo_recusado():
    for dados in (
            b'<svg><image><set attributeName="src" '
            b'to="https://evil.example/x.png"/></image>'
            b'<rect/></svg>' + b" " * 20,
            b"<svg><image><animate attributeName='srcset' "
            b"values='https://evil.example/x.png 1x'/></image>"
            b"<rect/></svg>" + b" " * 20,
            b'<svg><rect><set attributeName="poster" '
            b'to="capa.png"/></rect></svg>' + b" " * 20,
            b'<svg><rect><set attributeName="background" '
            b'to="fundo.png"/></rect></svg>' + b" " * 20,
            b'<svg><a href="#x"><set attributeName="ping" '
            b'to="https://evil.example/"/></a><rect/></svg>'
            + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_animacao_comum_aceita():
    assert detectar_tipo(
        b'<svg><circle r="1"><animate attributeName="opacity" '
        b'values="0;1"/></circle></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg><rect><set attributeName="fill" to="red"/></rect>'
        b'</svg>' + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_smil_instalando_recurso_externo_recusado()
    test_animacao_comum_aceita()
    print("S-670 OK")
