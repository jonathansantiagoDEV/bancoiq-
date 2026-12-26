import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import mapas
def test_svg_ativo_recusado():
    for dados in [
        b"<svg xmlns='x' onload='alert(1)'><rect/></svg>",
        b"<svg xmlns='x'><script>alert(1)</script></svg>",
        b"<svg xmlns='x'><foreignObject><body>oi</body></foreignObject></svg>",
        b"<!DOCTYPE svg [<!ENTITY x 'y'>]><svg xmlns='x'>&x;</svg>",
        b"<svg xmlns='x'><a href='javascript:alert(1)'><text>x</text></a></svg>",
        b"<svg xmlns='x'><image href='https://exemplo.com/x.png'/></svg>",
        b"<html><body><svg xmlns='x'></svg></body></html>",
        b"<?xml version='1.0'?><html><svg xmlns='x'></svg></html>",
    ]:
        assert mapas.detectar_tipo(dados) is None, dados
def test_svg_estatico_aceito():
    assert mapas.detectar_tipo(b"<svg xmlns='x' width='10'><rect fill='red'/></svg>")=="image/svg+xml"
    assert mapas.detectar_tipo(b"<?xml version='1.0'?><!-- mapa --><svg xmlns='x'></svg>")=="image/svg+xml"
    assert mapas.detectar_tipo(b"<!DOCTYPE svg><svg xmlns='x'><use href='#a'/></svg>")=="image/svg+xml"
