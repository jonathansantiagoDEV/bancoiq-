"""S-634: texto em <details>/<dialog> fechado vazava para a lei.

html_to_text descartava oculto por display/visibility/opacity/
hidden (S-563/S-598/S-610/S-622), mas nao o conteudo que o
navegador nao mostra por estado: <details> sem open so exibe o
<summary> e <dialog> sem open nao exibe nada. Nota/artigo final
escondido assim entrava como texto vigente -- e ainda fazia o
marcador de lei completa valer com o trecho oculto na pagina.
Details/dialog abertos e o summary visivel seguem valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_details_e_dialog_fechados_nao_vazam():
    texto = html_to_text(
        "<html><body>"
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<details><summary>Resumo visivel</summary>"
        "<p>Art. 99. Nota oculta no details fechado.</p></details>"
        "<dialog><p>Art. 98. Trecho no dialog fechado.</p></dialog>"
        "</body></html>")
    assert "Art. 99" not in texto, texto
    assert "Art. 98" not in texto, texto
    assert "Art. 1" in texto, texto
    assert "Resumo visivel" in texto, texto


def test_abertos_seguem_valendo():
    texto = html_to_text(
        "<html><body>"
        "<details open><summary>Resumo</summary>"
        "<p>Art. 2. Details aberto segue.</p></details>"
        "<dialog open><p>Art. 3. Dialog aberto segue.</p></dialog>"
        "</body></html>")
    assert "Art. 2" in texto, texto
    assert "Art. 3" in texto, texto


if __name__ == "__main__":
    test_details_e_dialog_fechados_nao_vazam()
    test_abertos_seguem_valendo()
    print("S-634 OK")
