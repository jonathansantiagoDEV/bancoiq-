"""S-586: SVG valido com comentario longo antes da raiz era recusado.

detectar_tipo so olhava os primeiros 8192 caracteres para achar
a raiz <svg>, pulando declaracao/comentario/doctype: mapa
exportado com comentario de cabecalho maior que isso (licenca,
metadados do editor) nao alcancava a raiz na janela e voltava
None, como se nao fosse imagem. A trava de conteudo ativo ja
varre o texto inteiro; a raiz tambem. HTML com svg dentro e
script apos comentario longo seguem recusados.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402

_LONGO = b"<!--" + b" mapa exportado pelo editor " * 400 + b"-->"


def test_svg_apos_comentario_longo_aceito():
    dados = (_LONGO + b'<svg xmlns="http://www.w3.org/2000/svg">'
             b"<rect width='1' height='1'/></svg>" + b" " * 20)
    assert detectar_tipo(dados) == "image/svg+xml"
    # declaracao XML + comentario longo + doctype simples idem
    dados = (b"<?xml version='1.0'?>" + _LONGO
             + b"<!DOCTYPE svg><svg><rect/></svg>" + b" " * 20)
    assert detectar_tipo(dados) == "image/svg+xml"


def test_ativo_e_html_apos_comentario_longo_recusados():
    assert detectar_tipo(
        _LONGO + b"<svg><script>alert(1)</script></svg>"
        + b" " * 20) is None
    assert detectar_tipo(
        _LONGO + b"<html><body><svg><rect/></svg></body></html>"
        + b" " * 20) is None


if __name__ == "__main__":
    test_svg_apos_comentario_longo_aceito()
    test_ativo_e_html_apos_comentario_longo_recusados()
    print("S-586 OK")
