"""S-598: oculto/tachado por seletor de id vazava para a lei.

html_to_text aplicava a folha <style> so para seletor simples
de classe (.oculto, span.revogado, S-563): regra por id
(#oculto{display:none}, #revogado{line-through}) nao era
lida, e trecho oculto ou redacao revogada entrava como texto
vigente. Id sem regra e inline que reexibe seguem valendo,
igual a classe.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_id_oculto_e_tachado_nao_vazam():
    texto = html_to_text(
        "<html><head><style>"
        "#oculto{display:none}"
        "p#invisivel{visibility:hidden}"
        "#revogado{text-decoration:line-through}"
        "</style></head><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p id='oculto'>Art. 99. Nota oculta da pagina.</p>"
        "<p id='invisivel'>Art. 98. Trecho invisivel.</p>"
        "<p>Art. 2. <span id='revogado'>redacao antiga</span> "
        "segue vigente.</p>"
        "</body></html>")
    assert "Art. 99" not in texto, texto
    assert "Art. 98" not in texto, texto
    assert "redacao antiga" not in texto, texto
    assert "Art. 1" in texto and "segue vigente" in texto, texto


def test_id_sem_regra_e_inline_que_reexibe_ficam():
    texto = html_to_text(
        "<html><head><style>#oculto{display:none}</style></head>"
        "<body>"
        "<p id='sem-regra'>Art. 1. Id sem regra na pagina.</p>"
        "<p id='oculto' style='display:block'>"
        "Art. 2. Inline reexibe o trecho.</p>"
        "</body></html>")
    assert "Art. 1" in texto, texto
    assert "Art. 2" in texto, texto


if __name__ == "__main__":
    test_id_oculto_e_tachado_nao_vazam()
    test_id_sem_regra_e_inline_que_reexibe_ficam()
    print("S-598 OK")
