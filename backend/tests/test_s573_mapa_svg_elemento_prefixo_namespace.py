"""S-573: elemento ativo com prefixo de namespace passava no SVG.

A trava recusava <script>/<foreignObject> e os elementos HTML
ativos do S-526 pelo nome literal, mas em documento XML o nome
e o local: <x:script xmlns:x=".../svg"> e o mesmo script, e
<h:iframe xmlns:h=".../xhtml"> e o mesmo iframe. Com prefixo,
o mapa ativo entrava como image/svg+xml. Elemento comum com
prefixo (<x:rect>, <x:metadata>) segue imagem valida.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s573.db")

from app.services.mapas import detectar_tipo  # noqa: E402

_SVG = "http://www.w3.org/2000/svg"
_XHTML = "http://www.w3.org/1999/xhtml"


def _svg(corpo: bytes) -> bytes:
    return (b'<svg xmlns="' + _SVG.encode() + b'">' + corpo
            + b"</svg>" + b" " * 20)


def test_elemento_ativo_com_prefixo_recusado():
    for dados in (
        _svg(b'<x:script xmlns:x="' + _SVG.encode()
             + b'">alert(1)</x:script>'),
        _svg(b'<x:foreignObject xmlns:x="' + _SVG.encode()
             + b'"><p>oi</p></x:foreignObject>'),
        _svg(b'<h:iframe xmlns:h="' + _XHTML.encode()
             + b'" src="#x"></h:iframe>'),
        _svg(b'<h:meta xmlns:h="' + _XHTML.encode()
             + b'" http-equiv="refresh" content="0;url=#x"/>'),
        _svg(b'<h:form xmlns:h="' + _XHTML.encode()
             + b'" action="#x"></h:form>'),
    ):
        assert detectar_tipo(dados) is None, dados


def test_elemento_comum_com_prefixo_segue_aceito():
    assert detectar_tipo(_svg(
        b'<x:rect xmlns:x="' + _SVG.encode()
        + b'" width="1" height="1"/>')) == "image/svg+xml"
    assert detectar_tipo(_svg(
        b"<metadata><title>mapa</title></metadata>"
        b'<x:text xmlns:x="' + _SVG.encode()
        + b'">rotulo</x:text>')) == "image/svg+xml"
    assert detectar_tipo(_svg(b"<rect/>")) == "image/svg+xml"


if __name__ == "__main__":
    test_elemento_ativo_com_prefixo_recusado()
    test_elemento_comum_com_prefixo_segue_aceito()
    print("S-573 OK")
