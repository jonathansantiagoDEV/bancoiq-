"""S-526: SVG com elemento HTML ativo passava como mapa.

A trava recusava script/evento/foreignObject/href externo, mas
elemento HTML dentro do <svg> nao era conferido: <meta
http-equiv="refresh"> redireciona quem abre o mapa, <embed>/<img>
carregam recurso externo e <form>/<base>/<iframe> sao conteudo
ativo -- nenhum e elemento SVG. Mapa e imagem, nao programa
(mesma regra do S-288). <metadata> e <image href="#...">, que sao
SVG de verdade, seguem aceitos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.mapas import detectar_tipo  # noqa: E402


def _svg(corpo: str) -> bytes:
    return (f'<svg xmlns="http://www.w3.org/2000/svg">{corpo}</svg>'
            ).encode("utf-8") + b" " * 20


def test_elemento_html_ativo_recusado():
    for corpo in (
        '<meta http-equiv="refresh" content="0;url=https://evil.example/">',
        '<meta\thttp-equiv="refresh" content="0;url=https://evil.example/">',
        '<embed src="https://evil.example/x.html">',
        '<img src="https://evil.example/pixel.png">',
        '<form action="https://evil.example/"><input type="submit"></form>',
        '<base href="https://evil.example/">',
        '<iframe src="https://evil.example/"></iframe>',
        '<object data="https://evil.example/x"></object>',
        '<link rel="stylesheet" href="https://evil.example/x.css">',
    ):
        assert detectar_tipo(_svg(corpo)) is None, corpo


def test_svg_legitimo_segue_aceito():
    assert detectar_tipo(_svg(
        '<metadata>mapa do aluno</metadata>'
        '<a href="#interno"><text>mapa</text></a>'
        '<image href="#foto" width="10" height="10"/>'
        '<circle r="1"/>')) == "image/svg+xml"


if __name__ == "__main__":
    test_elemento_html_ativo_recusado()
    test_svg_legitimo_segue_aceito()
    print("S-526 OK")
