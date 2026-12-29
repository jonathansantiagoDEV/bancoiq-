"""S-550: SVG com xml:base redirecionava o fragmento interno.

S-538 so aceita href/url de fragmento interno ("#id") e S-526
recusa o elemento <base>, mas o atributo xml:base troca a base
de resolucao: <use href="#simbolo"> com xml:base externo busca
o simbolo em outro documento, igual ao href relativo recusado.
Mapa e imagem, nao programa: xml:base nao entra.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo  # noqa: E402


def _svg(corpo: str) -> bytes:
    return (f'<svg xmlns="http://www.w3.org/2000/svg">{corpo}</svg>'
            ).encode("utf-8") + b" " * 20


def test_xml_base_recusado():
    for dados in (
        b'<svg xmlns="http://www.w3.org/2000/svg" '
        b'xml:base="https://externo.example/mapa.svg">'
        b'<use href="#simbolo"/></svg>' + b" " * 20,
        _svg('<a xml:base="outro.svg" href="#interno"><text>x</text></a>'),
        _svg('<g xml:base = "../"><use href="#simbolo"/></g>'),
        _svg('<g xml&#58;base="https://externo.example/">'
             '<rect fill="url(#g)"/></g>'),
    ):
        assert detectar_tipo(dados) is None, dados


def test_fragmento_interno_sem_base_segue_aceito():
    assert detectar_tipo(_svg(
        '<defs><linearGradient id="g"/></defs>'
        '<a href="#interno"><text>mapa</text></a>'
        '<use href="#simbolo"/><rect fill="url(#g)"/>')) == "image/svg+xml"


if __name__ == "__main__":
    test_xml_base_recusado()
    test_fragmento_interno_sem_base_segue_aceito()
    print("S-550 OK")
