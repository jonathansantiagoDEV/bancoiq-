"""S-394: html_to_text perdia texto solto (fora de bloco) quando a
pagina tinha blocos, e o texto direto de um bloco com <li> dentro
(sumia o caput, ficavam so os itens). <li> orfao/sem <ul> ja vinha,
mas grudado; navegacao/rodape continuam fora."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_texto_solto_entre_blocos_nao_some():
    texto = html_to_text(
        "<body>Texto solto inicial da lei."
        "<p>Art. 1 Texto do artigo.</p>"
        "Solto entre blocos do texto."
        "<p>Art. 2 Outro artigo.</p>"
        "Texto solto final da lei.</body>")
    for dentro in ("Texto solto inicial", "Art. 1 Texto",
                   "Solto entre blocos", "Art. 2 Outro",
                   "Texto solto final"):
        assert dentro in texto, (dentro, texto)
    assert texto.index("inicial") < texto.index("Art. 1") \
        < texto.index("entre blocos") < texto.index("Art. 2") \
        < texto.index("final"), texto


def test_caput_com_li_sem_ul_nao_some():
    texto = html_to_text(
        "<body><div>Art. 1 Caput do artigo:"
        "<li>Inciso I do artigo</li>"
        "<li>Inciso II do artigo</li></div>"
        "<p>Art. 2 Texto seguinte.</p></body>")
    for dentro in ("Art. 1 Caput", "Inciso I", "Inciso II",
                   "Art. 2 Texto"):
        assert dentro in texto, (dentro, texto)


def test_texto_solto_na_ul_e_li_orfao():
    texto = html_to_text(
        "<body><p>Art. 1 Texto.</p>"
        "<ul>Introducao da lista de incisos:"
        "<li>Item um da lista</li><li>Item dois da lista</li></ul>"
        "<li>Item orfao fora da lista</li></body>")
    for dentro in ("Introducao da lista", "Item um", "Item dois",
                   "Item orfao"):
        assert dentro in texto, (dentro, texto)
    assert texto.count("Item um") == 1, texto


def test_solto_com_br_separa_e_nav_nao_vaza():
    texto = html_to_text(
        "<body><nav>Menu do portal oficial</nav>"
        "Art. 1 Texto solto da lei.<br>Art. 2 Outro texto solto."
        "<p>Art. 3 Bloco final.</p>"
        "<footer>Rodape do portal oficial</footer></body>")
    assert "Art. 1 Texto solto" in texto, texto
    assert "Art. 2 Outro" in texto, texto
    assert "Art. 3 Bloco" in texto, texto
    assert "Menu do portal" not in texto, texto
    assert "Rodape do portal" not in texto, texto


if __name__ == "__main__":
    test_texto_solto_entre_blocos_nao_some()
    test_caput_com_li_sem_ul_nao_some()
    test_texto_solto_na_ul_e_li_orfao()
    test_solto_com_br_separa_e_nav_nao_vaza()
    print("S-394 OK")
