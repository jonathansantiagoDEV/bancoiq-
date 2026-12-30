"""S-731: SVG com q:base literal carregava recurso fora.

A trava recusava o xml:base literal (S-550) e a animacao SMIL
da base com outro prefixo (S-719, attributeName="q:base"), mas
nao o atributo literal com outro prefixo ligado ao namespace
XML (q:base="https://evil.example/"): a base de resolucao troca
igual e o fragmento interno ("#x") passa a apontar para outro
documento. SVG comum e atributo data-base seguem aceitos.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s731.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_base_com_prefixo_recusado():
    for dados in (
            b'<svg xmlns:q="http://www.w3.org/XML/1998/namespace"'
            b' q:base="https://evil.example/">'
            b'<a href="#x"><rect/></a></svg>' + b" " * 20,
            b"<svg xmlns:base='http://www.w3.org/XML/1998/namespace'"
            b" base:base='https://evil.example/'>"
            b"<use href='#simbolo'/><rect/></svg>" + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_svg_comum_aceito():
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg" data-base="1">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_base_com_prefixo_recusado()
    test_svg_comum_aceito()
    print("S-731 OK")
