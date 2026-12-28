"""S-398: html_to_text perdia o texto direto de bloco com sub-bloco.

Bloco que continha outro bloco era pulado inteiro (so pega folha):
<li>Art. 1 caput<ul><li>I - inciso</li></ul></li> guardava so o
inciso e o caput sumia da lei; idem section/div/td com texto direto
antes/depois de um <p> filho. Texto direto e sub-bloco coexistem em
HTML de fonte oficial (lista aninhada, celula com paragrafo).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s398.db")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_li_aninhado_preserva_caput_e_inciso():
    texto = html_to_text(
        "<body><ul><li>Art. 1 caput do artigo."
        "<ul><li>I - inciso um</li><li>II - inciso dois</li></ul>"
        "</li></ul></body>")
    assert "Art. 1 caput" in texto, texto
    assert "inciso um" in texto and "inciso dois" in texto, texto
    assert texto.index("caput") < texto.index("inciso um"), texto
    assert texto.count("caput do artigo") == 1, texto


def test_texto_direto_antes_e_depois_do_filho():
    texto = html_to_text(
        "<body><section>Intro da secao"
        "<p>Art. 2 paragrafo filho.</p>Fecho da secao</section>"
        "<table><tr><td>Antes da celula<p>Meio da celula</p>"
        "Depois da celula</td></tr></table></body>")
    for dentro in ("Intro da secao", "Art. 2 paragrafo", "Fecho da secao",
                   "Antes da celula", "Meio da celula", "Depois da celula"):
        assert dentro in texto, (dentro, texto)
    assert texto.index("Intro") < texto.index("Art. 2") \
        < texto.index("Fecho"), texto


def test_inline_direto_nao_duplica_nem_sai_de_ordem():
    texto = html_to_text(
        "<body><div>Art. 3 <b>texto em negrito</b> do caput"
        "<p>Paragrafo unico do artigo.</p></div>"
        "<section><div><p>Art. 4 Unico.</p></div></section></body>")
    assert texto.count("texto em negrito") == 1, texto
    assert texto.count("Art. 4 Unico") == 1, texto
    assert "Paragrafo unico" in texto, texto


if __name__ == "__main__":
    test_li_aninhado_preserva_caput_e_inciso()
    test_texto_direto_antes_e_depois_do_filho()
    test_inline_direto_nao_duplica_nem_sai_de_ordem()
    print("S-398 OK")
