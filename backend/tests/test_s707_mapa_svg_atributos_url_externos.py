"""S-707: SVG com dynsrc/data/action externos carregava fora.

A trava de conteudo ativo recusava href/src/ping/srcset/
attributionsrc/background/poster externos literais
(S-538/S-633/S-646/S-658/S-683) e a animacao SMIL deles
(S-695), mas nao os outros atributos que apontam para fora
do arquivo: dynsrc/lowsrc/longdesc (imagem/descricao),
data/code/codebase/archive/classid (objeto/applet),
action/formaction (envio) e manifest (cache) -- nem a
animacao SMIL deles (attributeName="data"/"formaction").
So fragmento interno e SVG comum seguem aceitos, igual ao
src/href.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s707.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def test_atributo_url_externo_recusado():
    for atributo in ("dynsrc", "lowsrc", "longdesc", "data",
                     "code", "codebase", "archive", "classid",
                     "action", "formaction", "manifest"):
        dados = (f'<svg><image href="#g" {atributo}='
                 f'"https://evil.example/x"/><rect/></svg>'
                 ).encode() + b" " * 20
        assert detectar_tipo(dados) is None, atributo
    for dados in (
            b'<svg><image href="#g">'
            b'<animate attributeName="data" '
            b'values="https://evil.example/x"/></image>'
            b'<rect/></svg>' + b" " * 20,
            b"<svg><a href='#x'>"
            b"<set attributeName='formaction' "
            b"to='https://evil.example/reg'/></a>"
            b"<rect/></svg>" + b" " * 20):
        assert detectar_tipo(dados) is None, dados


def test_fragmento_interno_e_svg_comum_aceitos():
    assert detectar_tipo(
        b'<svg><image href="#g" dynsrc="#g" data="#g"/>'
        b'<rect/></svg>' + b" " * 20) == "image/svg+xml"
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b"<rect width='1' height='1'/></svg>"
        + b" " * 20) == "image/svg+xml"


if __name__ == "__main__":
    test_atributo_url_externo_recusado()
    test_fragmento_interno_e_svg_comum_aceitos()
    print("S-707 OK")
