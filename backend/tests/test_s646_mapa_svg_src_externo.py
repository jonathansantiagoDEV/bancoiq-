"""S-646: SVG com src externo carregava recurso fora do arquivo.

A trava de conteudo ativo recusava href/url/@import/ping
externos (S-313/S-538/S-633) e os elementos HTML ativos
conhecidos (S-526), mas nao o atributo src: <image src=
"https://...">, <use src="outro.svg#a">, <bgsound src=...>
e o <fencedframe src="https://..."> (elemento de incorporacao
igual ao <iframe> ja bloqueado, fora da lista) passavam como
image/svg+xml. Src so para fragmento interno e SVG comum
seguem aceitos, igual ao href.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_src_externo_recusado():
    for dados in (
            b'<svg><image src="https://evil.example/x.png"/>'
            b'<rect/></svg>' + b" " * 20,
            b"<svg><use src='outro.svg#a'/><rect/></svg>"
            + b" " * 20,
            b'<svg><bgsound src="https://evil.example/x.mp3"/>'
            b'<rect/></svg>' + b" " * 20,
            b'<svg><fencedframe src="https://evil.example/x">'
            b'</fencedframe><rect/></svg>' + b" " * 20,
            b'<svg><fencedframe></fencedframe><rect/></svg>'
            + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_src_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><image src="#g"/><rect/></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_src_externo_recusado()
    test_src_interno_e_svg_comum_aceitos()
    print("S-646 OK")
