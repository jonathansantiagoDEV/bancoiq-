"""S-587: comentario CSS no style inline escondia o oculto/tachado.

html_to_text removia display/visibility/line-through do style
inline comparando o texto sem espacos, mas comentario CSS e
valido entre os tokens ("display:/**/none",
"text-decoration:/**/line-through"): o navegador oculta/tacha e
a comparacao nao casava -- trecho oculto ou redacao revogada
entrava como texto vigente da lei. A folha <style> ja tinha o
comentario removido (S-563); o inline nao. Style que reexibe
com comentario segue valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_oculto_e_tachado_com_comentario_css_nao_vazam():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p style='display:/**/none'>Art. 99. Nota oculta.</p>"
        "<p>Art. 2. <span style='text-decoration:/**/line-through'>"
        "redacao antiga</span> texto vigente.</p>"
        "<p style='visibility:/*x*/hidden'>Art. 98. Invisivel.</p>"
        "</body></html>")
    assert "Art. 99" not in texto, texto
    assert "redacao antiga" not in texto, texto
    assert "Art. 98" not in texto, texto
    assert "Art. 1" in texto and "Art. 2" in texto, texto


def test_inline_que_reexibe_com_comentario_fica():
    texto = html_to_text(
        "<html><head><style>.oculto{display:none}</style></head>"
        "<body>"
        "<p class='oculto' style='display:/**/block'>"
        "Art. 3. Inline reexibe o trecho.</p>"
        "</body></html>")
    assert "Art. 3" in texto, texto


if __name__ == "__main__":
    test_oculto_e_tachado_com_comentario_css_nao_vazam()
    test_inline_que_reexibe_com_comentario_fica()
    print("S-587 OK")
