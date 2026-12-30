"""S-683: SVG com attributionsrc externo registrava fora do arquivo.

A trava de conteudo ativo recusava href/src/ping/url externos
(S-313/S-538/S-633/S-646), mas nao o attributionsrc do <a>: o
navegador envia a requisicao de registro de atribuicao ao
endereco indicado (lista de URLs, igual ao ping), mesmo com o
href interno ("#x"). Qualquer item da lista fora de fragmento
interno ("#a https://...") recebe o registro. So fragmento
interno e SVG comum seguem aceitos, igual ao href/ping.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_attributionsrc_externo_recusado():
    for dados in (
            b'<svg><a href="#x" '
            b'attributionsrc="https://evil.example/reg">'
            b'<text>x</text></a><rect/></svg>' + b" " * 20,
            b"<svg><a href='#x' attributionsrc='outro.example/reg'>"
            b"<text>x</text></a><rect/></svg>" + b" " * 20,
            b'<svg><a href="#x" '
            b'attributionsrc="#a https://evil.example/reg">'
            b'<text>x</text></a><rect/></svg>' + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_fragmento_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><a href="#x" attributionsrc="#a">'
        b'<text>x</text></a><rect/></svg>'
        + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_attributionsrc_externo_recusado()
    test_fragmento_interno_e_svg_comum_aceitos()
    print("S-683 OK")
