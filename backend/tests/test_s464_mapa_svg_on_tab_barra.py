"""S-464: SVG com on* separado por tab/newline/CR/barra passava da
trava de conteudo ativo dos mapas.

A checagem removia tab/CR/LF do texto inteiro (para pegar
java<TAB>script:) e depois procurava "\\son[a-z]+=" — a remocao
apagava justamente o separador antes do atributo, e "/" (que o
parser HTML ignora antes de atributo) tambem nao era separador
reconhecido. <svg\\tonload=...> e <svg/onload=...> entravam como
image/svg+xml, contra a regra do S-288/S-313/S-410.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo


def test_on_com_separador_alternativo_recusado():
    for svg in (
        b'<svg\tonload="alert(1)" xmlns="http://www.w3.org/2000/svg"></svg>',
        b'<svg\nonload="alert(1)"></svg>',
        b'<svg\ronload="alert(1)"></svg>',
        b'<svg/onload="alert(1)"></svg>',
        b'<svg><animate\tonbegin="alert(1)"/></svg>',
        b'<svg><circle r="1"/onclick="alert(1)"/></svg>',
        b'<svg onload="alert(1)"></svg>',  # ja recusado antes (S-288)
    ):
        assert detectar_tipo(svg) is None, svg


def test_svg_limpo_segue():
    assert detectar_tipo(
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b'<rect width="10" height="10"/></svg>') == "image/svg+xml"
    # palavra com "on" no texto nao e atributo
    assert detectar_tipo(
        b'<svg><text>online sempre</text></svg>') == "image/svg+xml"


if __name__ == "__main__":
    test_on_com_separador_alternativo_recusado()
    test_svg_limpo_segue()
    print("S-464 OK")
