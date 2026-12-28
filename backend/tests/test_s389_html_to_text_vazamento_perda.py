"""S-389: html_to_text vazava texto oculto e perdia texto de
blocos fora da lista fixa (p/h/li/div/td).

Vazava: display:none, atributo hidden, visibility:hidden e o
<title> quando a pagina nao tinha bloco (fallback get_text).
Perdia: th/caption de tabela (anexo de lei), dt/dd, blockquote,
section/article com texto direto. Script/style/noscript ja saiam
e continuam fora; bloco aninhado nao duplica.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.lei_seca import html_to_text  # noqa: E402


def test_oculto_e_script_nao_vazam():
    texto = html_to_text(
        "<html><head><title>Titulo da pagina</title>"
        "<style>.x{color:red}</style><script>var a=1</script></head>"
        "<body><p style='display:none'>Oculto display</p>"
        "<p hidden>Oculto hidden</p>"
        "<p>Art. 1 Texto <span style='visibility:hidden'>invisivel"
        "</span> vigente.</p><script>alert(2)</script>"
        "<noscript>Sem script</noscript></body></html>")
    for fora in ("Oculto", "invisivel", "Titulo da pagina", "var a",
                 "alert", "Sem script", "color"):
        assert fora not in texto, (fora, texto)
    assert "Art. 1 Texto" in texto and "vigente" in texto, texto


def test_titulo_nao_vaza_no_fallback():
    texto = html_to_text(
        "<html><head><title>Titulo Lei</title></head>"
        "<body>Corpo solto sem bloco</body></html>")
    assert "Corpo solto" in texto and "Titulo" not in texto, texto


def test_blocos_fora_da_lista_nao_somem():
    texto = html_to_text(
        "<body><table><caption>Quadro anexo</caption>"
        "<tr><th>Cabecalho coluna</th><td>celula valor</td></tr>"
        "</table><dl><dt>Termo definido</dt>"
        "<dd>Definicao do termo</dd></dl>"
        "<blockquote>Citacao do dispositivo</blockquote>"
        "<section>Texto direto da secao</section>"
        "<p>Art. 1 Texto.</p></body>")
    for dentro in ("Quadro anexo", "Cabecalho coluna", "celula valor",
                   "Termo definido", "Definicao do termo",
                   "Citacao do dispositivo", "Texto direto da secao",
                   "Art. 1 Texto"):
        assert dentro in texto, (dentro, texto)


def test_aninhado_nao_duplica():
    texto = html_to_text(
        "<body><section><div><p>Art. 1 Unico.</p></div></section>"
        "<ul><li>Art. 2 Item.</li></ul></body>")
    assert texto.count("Art. 1 Unico") == 1, texto
    assert texto.count("Art. 2 Item") == 1, texto


if __name__ == "__main__":
    test_oculto_e_script_nao_vazam()
    test_titulo_nao_vaza_no_fallback()
    test_blocos_fora_da_lista_nao_somem()
    test_aninhado_nao_duplica()
    print("S-389 OK")
