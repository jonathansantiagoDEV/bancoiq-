"""S-633: SVG com ping externo disparava requisicao fora do arquivo.

A trava de conteudo ativo recusava href/url/@import externos
(S-313/S-538), mas nao o atributo ping do <a> SVG: com href
interno ("#x") e ping="https://...", o navegador (SVGAElement
com ping, Chrome atual) envia POST para o endereco externo ao
seguir o link -- recurso fora do arquivo num mapa que e imagem.
Ping so para fragmento interno e SVG comum seguem aceitos,
igual ao href.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_ping_externo_recusado():
    for dados in (
            b'<svg><a href="#x" ping="https://evil.example/p">'
            b'<rect/></a></svg>' + b" " * 20,
            b"<svg><a href='#x' ping='externo.png'>"
            b"<rect/></a></svg>" + b" " * 20,
            b'<svg><a href="#x" ping = "https://evil.example/a '
            b'https://evil.example/b"><rect/></a></svg>'
            + b" " * 20,
            # lista: externo depois de fragmento interno idem
            b'<svg><a href="#x" ping="#y https://evil.example/p">'
            b'<rect/></a></svg>' + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_ping_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><a href="#x" ping="#y"><rect/></a></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_ping_externo_recusado()
    test_ping_interno_e_svg_comum_aceitos()
    print("S-633 OK")
