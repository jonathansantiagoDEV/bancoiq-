"""S-719: SVG com <animate attributeName="q:href"> carregava fora.

A trava recusava a animacao SMIL de href/xlink:href (S-410)
e dos outros atributos de recurso (S-695/S-707), e o
xml:base literal (S-550), mas a regex de attributeName so
conhecia nome sem prefixo (alem do xlink:href fixo): com
outro prefixo ligado ao namespace xlink
(attributeName="q:href") ou animando a base
(attributeName="xml:base"/"q:base", q no namespace XML), a
animacao instala o endereco/base externo sem atributo
literal, mesmo com o href interno -- igual ao prefixo de
elemento do S-573. Animacao comum e SVG comum seguem
aceitos.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s719.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_animate_attribute_name_com_prefixo_recusado():
    for dados in (
            b'<svg xmlns:q="http://www.w3.org/1999/xlink">'
            b'<a href="#x">'
            b'<animate attributeName="q:href" '
            b'values="https://evil.example/x"/></a>'
            b'<rect/></svg>' + b" " * 20,
            b'<svg><a href="#x">'
            b'<set attributeName="xml:base" '
            b'to="https://evil.example/"/></a>'
            b'<rect/></svg>' + b" " * 20,
            b'<svg xmlns:q="http://www.w3.org/XML/1998/namespace">'
            b'<use href="#simbolo">'
            b"<set attributeName='q:base' "
            b"to='https://evil.example/'/></use>"
            b'<rect/></svg>' + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_animacao_comum_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><circle r="1">'
        b'<animate attributeName="r" values="1;2"/></circle>'
        b'</svg>' + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_animate_attribute_name_com_prefixo_recusado()
    test_animacao_comum_e_svg_comum_aceitos()
    print("S-719 OK")
