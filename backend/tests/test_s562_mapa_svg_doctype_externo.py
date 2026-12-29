"""S-562: SVG com DOCTYPE SYSTEM/PUBLIC passava como mapa.

A trava recusava <!ENTITY (subconjunto interno), href/url
externo e xml:base, mas o identificador externo do DOCTYPE
(<!DOCTYPE svg SYSTEM "https://externo/x.dtd"> ou PUBLIC)
aponta para outro documento igual ao href relativo recusado
no S-538: aberto como documento, o parser XML busca o DTD
externo. Mapa e imagem, nao programa: DOCTYPE so vale o
simples, sem identificador externo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s562.db")

from app.services.mapas import detectar_tipo  # noqa: E402

_RAIZ = b'<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>' + b" " * 20


def test_doctype_externo_recusado():
    for dados in (
        b'<!DOCTYPE svg SYSTEM "https://externo.example/x.dtd">' + _RAIZ,
        b"<!DOCTYPE svg SYSTEM 'externo.dtd'>" + _RAIZ,
        b'<!DOCTYPE svg PUBLIC "-//X//DTD//EN" '
        b'"https://externo.example/x.dtd">' + _RAIZ,
        b'<?xml version="1.0"?>\n<!DOCTYPE svg\n'
        b'  SYSTEM "https://externo.example/x.dtd">\n' + _RAIZ,
    ):
        assert detectar_tipo(dados) is None, dados


def test_doctype_simples_segue_aceito():
    assert detectar_tipo(b"<!DOCTYPE svg>" + _RAIZ) == "image/svg+xml"
    assert detectar_tipo(
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b"<!DOCTYPE svg>" + _RAIZ) == "image/svg+xml"
    assert detectar_tipo(_RAIZ) == "image/svg+xml"


if __name__ == "__main__":
    test_doctype_externo_recusado()
    test_doctype_simples_segue_aceito()
    print("S-562 OK")
