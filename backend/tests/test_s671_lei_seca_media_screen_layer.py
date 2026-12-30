"""S-671: oculto em @media screen/@layer vazava para a lei.

_classes_css_ocultas_tachadas descartava toda regra dentro de
@media (S-563, para @media print nao apagar texto da tela),
mas @media screen/all e @layer valem na tela sem condicao de
viewport: trecho oculto/tachado assim entrava como texto
vigente. @media print, @media screen com condicao de largura
e @media not screen seguem sem apagar nada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def _texto(css, corpo):
    return html_to_text(
        f"<html><head><style>{css}</style></head>"
        f"<body>{corpo}</body></html>")


def test_media_screen_e_layer_ocultos_nao_vazam():
    texto = _texto(
        "@media screen{.oculto{display:none}}"
        "@media all{.tachado{text-decoration:line-through}}"
        "@layer{.invisivel{visibility:hidden}}",
        "<p>Art. 1. Texto vigente da lei.</p>"
        "<p class='oculto'>Art. 99. Nota oculta na tela.</p>"
        "<p>Art. 2. <span class='tachado'>redacao antiga</span> "
        "segue vigente.</p>"
        "<p class='invisivel'>Art. 98. Nota invisivel.</p>")
    for oculto in ("Art. 99", "redacao antiga", "Art. 98"):
        assert oculto not in texto, texto
    assert "Art. 1" in texto, texto
    assert "segue vigente" in texto, texto


def test_media_condicional_e_print_seguem_valendo():
    texto = _texto(
        "@media print{.so-impressao{display:none}}"
        "@media screen and (max-width:600px)"
        "{.estreito{display:none}}"
        "@media not screen{.fora-tela{display:none}}",
        "<p class='so-impressao'>Art. 1. Oculto so no papel.</p>"
        "<p class='estreito'>Art. 2. Oculto so em tela estreita.</p>"
        "<p class='fora-tela'>Art. 3. Oculto fora da tela.</p>")
    for dentro in ("Art. 1", "Art. 2", "Art. 3"):
        assert dentro in texto, (dentro, texto)


if __name__ == "__main__":
    test_media_screen_e_layer_ocultos_nao_vazam()
    test_media_condicional_e_print_seguem_valendo()
    print("S-671 OK")
