"""S-330: SVG ativo passava com entidade ou tab no href
(java&#x73;cript:, java<TAB>script:) — o navegador decodifica e
remove o tab. Correcao: decodificar entidades e remover tab/CR/LF
antes das checagens do S-288/S-313.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.mapas import detectar_tipo


def test_svg_href_codificado_recusado():
    assert detectar_tipo(
        b'<svg><a href="java&#x73;cript:alert(1)"><text>x</text></a></svg>'
    ) is None
    assert detectar_tipo(
        b'<svg><a href="java\tscript:alert(1)"><text>x</text></a></svg>'
    ) is None
    assert detectar_tipo(
        b'<svg><a href="&#106;avascript:alert(1)"><text>x</text></a></svg>'
    ) is None


def test_svg_limpo_segue_aceito():
    assert detectar_tipo(
        b'<svg><a href="#nota"><text>mapa</text></a></svg>'
    ) == "image/svg+xml"
