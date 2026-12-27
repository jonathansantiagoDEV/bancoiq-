"""S-313: SVG com <style>@import url(http://...)</style> e
<a href="https:evil.example"> (esquema sem //) passava na trava de
conteudo ativo do S-288. Recusar @import, url( com esquema ou // e
href/xlink:href com qualquer esquema; SVG limpo e href interno (#id)
continuam aceitos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import mapas


def test_svg_import_recusado():
    for dados in [
        b"<svg xmlns='x'><style>@import url(http://evil.example/x.css);</style><rect/></svg>",
        b'<svg xmlns="x"><style>@import "https://evil.example/x.css";</style><rect/></svg>',
        b"<svg xmlns='x'><style>@import 'outro.css';</style><rect/></svg>",
        b"<svg xmlns='x'><style> @IMPORT url( x.css ) </style><rect/></svg>",
    ]:
        assert mapas.detectar_tipo(dados) is None, dados


def test_svg_url_com_esquema_ou_barra_barra_recusado():
    for dados in [
        b"<svg xmlns='x'><rect fill='url(https://evil.example/x)'/></svg>",
        b"<svg xmlns='x'><rect fill='url(//evil.example/x)'/></svg>",
        b'<svg xmlns="x"><style>.a{fill:url( "data:image/svg+xml,x" )}</style><rect/></svg>',
        b"<svg xmlns='x'><style>.a{background:url(file:///etc/passwd)}</style><rect/></svg>",
    ]:
        assert mapas.detectar_tipo(dados) is None, dados


def test_svg_href_com_esquema_sem_barra_barra_recusado():
    for dados in [
        b"<svg xmlns='x'><a href='https:evil.example'><text>x</text></a></svg>",
        b"<svg xmlns='x'><a href='http:evil.example'><text>x</text></a></svg>",
        b"<svg xmlns='x'><image href='data:image/png;base64,AAAA'/></svg>",
        b"<svg xmlns='x'><a href='file:///etc/passwd'><text>x</text></a></svg>",
        b"<svg xmlns='x'><use xlink:href='https:evil.example#x'/></svg>",
        b"<svg xmlns='x'><a href=' javascript:alert(1)'><text>x</text></a></svg>",
        b"<svg xmlns='x'><a href='//evil.example'><text>x</text></a></svg>",
    ]:
        assert mapas.detectar_tipo(dados) is None, dados


def test_svg_limpo_e_href_interno_aceitos():
    for dados in [
        b"<svg xmlns='x' width='10'><rect fill='red'/></svg>",
        b"<svg xmlns='x'><defs><linearGradient id='g'/></defs>"
        b"<rect fill='url(#g)'/></svg>",
        b"<svg xmlns='x'><use href='#a'/><use xlink:href='#b'/></svg>",
        b"<svg xmlns='x'><style>.a{fill:#123456}</style><rect class='a'/></svg>",
        b"<?xml version='1.0'?><!-- mapa --><svg xmlns='x'><text>oi</text></svg>",
    ]:
        assert mapas.detectar_tipo(dados) == "image/svg+xml", dados
