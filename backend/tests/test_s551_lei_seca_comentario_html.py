"""S-551: comentario HTML solto vazava para o texto da lei.

Comentario fora de bloco (direto no body, entre paragrafos) e
NavigableString no BeautifulSoup e entrava como linha propria
no html_to_text: nota interna da pagina oficial virava texto
da lei, podendo ate fingir artigo que nao esta no corpo.
Comentario nao e texto vigente (padrao S-389).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/s551.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_comentario_solto_nao_vaza():
    texto = html_to_text(
        "<html><body><!-- Art. 99. Nota interna da pagina -->"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<!-- revisao antiga do art. 2 -->"
        "<p>Art. 2. Outro texto vigente.</p></body></html>")
    assert "Art. 99" not in texto, texto
    assert "Nota interna" not in texto, texto
    assert "revisao antiga" not in texto, texto
    assert "Art. 1. Texto vigente da lei." in texto, texto
    assert "Art. 2. Outro texto vigente." in texto, texto


def test_so_comentario_nao_vira_texto():
    texto = html_to_text(
        "<html><body><!-- Art. 99. So comentario --></body></html>")
    assert "Art. 99" not in texto, texto


if __name__ == "__main__":
    test_comentario_solto_nao_vaza()
    test_so_comentario_nao_vira_texto()
    print("S-551 OK")
