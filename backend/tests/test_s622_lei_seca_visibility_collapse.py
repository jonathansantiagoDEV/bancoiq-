"""S-622: trecho com visibility:collapse vazava para a lei.

html_to_text descartava visibility:hidden (inline, classe e
id -- S-563/S-598) e opacity:0 (S-610), mas nao
visibility:collapse, que fora de linha/coluna de tabela o
navegador trata como hidden: nota oculta na pagina (inline,
.classe ou #id na folha <style>) entrava como texto vigente.
Classe/id sem regra e inline que reexibe (visibility:visible)
seguem valendo, igual ao hidden.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s611.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_visibility_collapse_nao_vaza():
    texto = html_to_text(
        "<html><head><style>"
        ".oculto{visibility:collapse}"
        "#nota{visibility:collapse}"
        "</style></head><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p class='oculto'>Art. 99. Nota oculta da pagina.</p>"
        "<p id='nota'>Art. 98. Trecho colapsado.</p>"
        "<p style='visibility:collapse'>"
        "Art. 97. Inline colapsado.</p>"
        "</body></html>")
    assert "Art. 99" not in texto, texto
    assert "Art. 98" not in texto, texto
    assert "Art. 97" not in texto, texto
    assert "Art. 1" in texto, texto


def test_sem_regra_e_inline_que_reexibe_ficam():
    texto = html_to_text(
        "<html><head><style>.oculto{visibility:collapse}</style>"
        "</head><body>"
        "<p class='sem-regra'>Art. 1. Classe sem regra segue.</p>"
        "<p class='oculto' style='visibility:visible'>"
        "Art. 2. Inline reexibe o trecho.</p>"
        "</body></html>")
    assert "Art. 1" in texto, texto
    assert "Art. 2" in texto, texto


if __name__ == "__main__":
    test_visibility_collapse_nao_vaza()
    test_sem_regra_e_inline_que_reexibe_ficam()
    print("S-622 OK")
