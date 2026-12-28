"""S-410: SVG com <set>/<animate attributeName=on.../href> passava
da trava de conteudo ativo dos mapas (sem atributo on* literal)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo

def test_set_animate_recusados():
    for svg in (
        b'<svg><set attributeName="onmouseover" to="alert(1)"/></svg>',
        b'<svg><animate attributeName="href" values="https://evil.example"/></svg>',
        b"<svg><set attributeName='xlink:href' to='https://evil.example'/></svg>",
        b'<svg><animate attributeName="onclick" to="alert(1)"/></svg>',
    ):
        assert detectar_tipo(svg) is None, svg

def test_svg_limpo_segue():
    assert detectar_tipo(
        b'<svg><circle r="1"/><animate attributeName="r" values="1;2"/></svg>'
    ) == "image/svg+xml"

if __name__ == "__main__":
    test_set_animate_recusados(); test_svg_limpo_segue()
    print("S-410 OK")
