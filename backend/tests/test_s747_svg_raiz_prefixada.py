"""S-747: SVG valido com raiz prefixada por namespace
(<svg:svg xmlns:svg=".../svg">, forma que editores geram) era
recusado como mapa: a raiz so casava "<svg" pelado. Prefixo nao
muda o elemento; as travas de conteudo ativo seguem valendo
sobre o arquivo inteiro."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.mapas import detectar_tipo  # noqa: E402

_NS = b'xmlns:svg="http://www.w3.org/2000/svg"'


def test_raiz_prefixada_e_svg():
    dados = (b'<svg:svg ' + _NS + b' width="10" height="10">'
             b'<svg:rect width="10" height="10"/></svg:svg>')
    assert detectar_tipo(dados) == "image/svg+xml"
    com_decl = (b'<?xml version="1.0" encoding="UTF-8"?>\n'
                b'<!-- mapa -->\n' + dados)
    assert detectar_tipo(com_decl) == "image/svg+xml"
    # controle: raiz pelada segue aceita
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg" width="10">'
        b'<rect width="10"/></svg>') == "image/svg+xml"


def test_prefixada_ativa_segue_recusada():
    for corpo in (b'<svg:script>alert(1)</svg:script>',
                  b'<svg:a href="https://exemplo.invalid/x">'
                  b'<svg:text>x</svg:text></svg:a>'):
        dados = b'<svg:svg ' + _NS + b'>' + corpo + b'</svg:svg>'
        assert detectar_tipo(dados) is None, dados
    com_onload = (b'<svg:svg ' + _NS +
                  b' onload="alert(1)"><svg:rect/></svg:svg>')
    assert detectar_tipo(com_onload) is None


def test_nao_svg_segue_recusado():
    assert detectar_tipo(
        b'<svg:svgfoo ' + _NS + b'></svg:svgfoo>') is None
    assert detectar_tipo(
        b'<html><body><svg width="10"></svg></body></html>') is None
