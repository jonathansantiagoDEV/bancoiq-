"""S-538: SVG com href/url relativo passava como mapa.

A trava recusava href com esquema, "//" e barra invertida
(S-313/S-500), mas href relativo ("externo.png",
"outro.svg#x", "/api/...") e url(externo.png) carregam
recurso de fora do arquivo igual: o mapa servido sozinho
busca outro endereco da origem. Mapa e imagem, nao
programa: href/url so vale fragmento interno ("#id").
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo  # noqa: E402


def _svg(corpo: str) -> bytes:
    return (f'<svg xmlns="http://www.w3.org/2000/svg">{corpo}</svg>'
            ).encode("utf-8") + b" " * 20


def test_href_relativo_recusado():
    for corpo in (
        '<image href="externo.png" width="10" height="10"/>',
        '<use href="outro.svg#simbolo"/>',
        '<use xlink:href="../outro.svg#simbolo"/>',
        '<a href="/api/segredo"><text>x</text></a>',
        '<a href="?download=1"><text>x</text></a>',
        "<image href=externo.png width='10'/>",
        '<rect fill="url(externo.png)"/>',
        '<style>.a{background:url( externo.png )}</style><rect/>',
    ):
        assert detectar_tipo(_svg(corpo)) is None, corpo


def test_fragmento_interno_segue_aceito():
    assert detectar_tipo(_svg(
        '<defs><linearGradient id="g"/></defs>'
        '<a href="#interno"><text>mapa</text></a>'
        '<use href="#simbolo"/><use xlink:href="#outro"/>'
        '<rect fill="url(#g)"/><circle r="1"/>')) == "image/svg+xml"


if __name__ == "__main__":
    test_href_relativo_recusado()
    test_fragmento_interno_segue_aceito()
    print("S-538 OK")
