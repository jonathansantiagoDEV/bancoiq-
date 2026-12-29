"""S-563: oculto/tachado por classe CSS vazava para a lei.

html_to_text removia display/visibility/line-through do style
INLINE (S-389) e descartava a folha <style> sem aplicar: trecho
revogado ou oculto por classe definida na pagina
(.revogado{text-decoration:line-through},
.oculto{display:none}) entrava como texto vigente, com a
redacao antiga junto da nova. Classe so conta com a regra na
propria pagina; style inline que reexibe vence a classe, e
regra dentro de @media nao apaga texto da tela.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s563.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_classe_tachada_e_oculta_nao_vazam():
    texto = html_to_text(
        "<html><head><style>"
        ".revogado{text-decoration:line-through}"
        ".oculto{display:none}"
        "span.invisivel{visibility:hidden}"
        "</style></head><body>"
        "<p>Art. 1. <span class='revogado'>redacao antiga</span> "
        "texto vigente.</p>"
        "<p class='oculto'>Art. 99. Nota oculta da pagina.</p>"
        "<p>Art. 2. <span class='invisivel'>trecho invisivel</span> "
        "segue vigente.</p>"
        "</body></html>")
    assert "redacao antiga" not in texto, texto
    assert "Art. 99" not in texto, texto
    assert "trecho invisivel" not in texto, texto
    assert "texto vigente" in texto, texto
    assert "segue vigente" in texto, texto


def test_classe_sem_regra_e_inline_que_reexibe_ficam():
    texto = html_to_text(
        "<html><head><style>"
        ".oculto{display:none}"
        "@media print{.so-impressao{display:none}}"
        ".destaque{color:red}"
        "</style></head><body>"
        "<p class='destaque'>Art. 1. Texto em destaque vigente.</p>"
        "<p class='sem-regra'>Art. 2. Classe sem regra na pagina.</p>"
        "<p class='oculto' style='display:block'>Art. 3. Inline reexibe.</p>"
        "<p class='so-impressao'>Art. 4. Oculto so na impressao.</p>"
        "</body></html>")
    for dentro in ("Art. 1", "Art. 2", "Art. 3", "Art. 4"):
        assert dentro in texto, (dentro, texto)


if __name__ == "__main__":
    test_classe_tachada_e_oculta_nao_vazam()
    test_classe_sem_regra_e_inline_que_reexibe_ficam()
    print("S-563 OK")
