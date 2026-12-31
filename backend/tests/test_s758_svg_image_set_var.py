"""S-758: image-set()/cross-fade()/image() com var(--x) carregam o
recurso externo guardado na custom property ("--x:'https://...';
background-image:image-set(var(--x) 1x)") sem string nem url(
literais na funcao -- a trava do S-597/S-609 so via a string
direta e o SVG com recurso externo entrava como mapa. var() fora
dessas funcoes (fill:var(--x) com url(#g) interno) segue aceito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s758.db")

from app.services.mapas import detectar_tipo  # noqa: E402

_EXTERNO = b"https://evil.example/x.png"


def _svg(estilo: bytes) -> bytes:
    return (b'<svg xmlns="http://www.w3.org/2000/svg"><style>'
            + estilo
            + b'</style><rect class="a" width="10" height="10"/></svg>')


def test_image_set_com_var_externa_recusado():
    for estilo in (
            b":root{--x:'" + _EXTERNO + b"'} "
            b".a{background-image:image-set(var(--x) 1x)}",
            b":root{--x:'" + _EXTERNO + b"'} "
            b".a{background-image:cross-fade(var(--x) 50%, url(#g))}",
            b":root{--x:'" + _EXTERNO + b"'} "
            b".a{background-image:image(var(--x))}",
            # string direta segue recusada (S-597)
            b".a{background-image:image-set('" + _EXTERNO + b"' 1x)}"):
        assert detectar_tipo(_svg(estilo)) is None, estilo


def test_var_interna_fora_de_image_set_aceita():
    svg = (b'<svg xmlns="http://www.w3.org/2000/svg"><style>'
           b':root{--x:url(#g)} .a{fill:var(--x)}</style>'
           b'<defs><linearGradient id="g"/></defs>'
           b'<rect class="a" width="10" height="10"/></svg>')
    assert detectar_tipo(svg) == "image/svg+xml"
    # image-set com fragmento interno direto segue aceito (S-597)
    assert detectar_tipo(_svg(
        b".a{background-image:image-set(url(#g) 1x)}")) == "image/svg+xml"
