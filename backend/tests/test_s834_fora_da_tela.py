"""S-834: trecho deslocado para fora da tela
("text-indent:-9999px", "position:absolute;left:-9999px",
"transform:translateX(-9999px)", formas classicas de texto
so para leitor de tela/substituicao de imagem) renderiza
invisivel igual ao clip total, mas so display/visibility/
opacity/clip/dimensao eram lidos e o trecho oculto vazava
para o texto da lei. Deslocamento pequeno, left sem
posicionamento e inline que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.fora{text-indent:-9999px}
.posicao{position:absolute;left:-9999px}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="text-indent:-9999px">TRECHO-INDENT nao aparece.</p>
<p style="position:absolute;left:-9999px">TRECHO-LEFT nao aparece.</p>
<p style="position:fixed;top:-9999px">TRECHO-TOP nao aparece.</p>
<p style="transform:translateX(-9999px)">TRECHO-TRANSLATE nao aparece.</p>
<p class="fora">TRECHO-CLASSE-INDENT nao aparece.</p>
<p class="posicao">TRECHO-CLASSE-POSICAO nao aparece.</p>
<p class="fora" style="text-indent:0">Trecho reexibido pelo indent.</p>
<p class="posicao" style="left:0">Trecho reexibido pelo left.</p>
<p style="text-indent:-10px">Trecho indent pequeno visivel.</p>
<p style="left:-9999px">Trecho left sem posicao visivel.</p>
<p style="position:absolute;left:10px">Trecho posicao normal visivel.</p>
<p style="transform:translateX(-10px)">Trecho translate pequeno visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_fora_da_tela_some():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-INDENT", "TRECHO-LEFT", "TRECHO-TOP",
                     "TRECHO-TRANSLATE", "TRECHO-CLASSE-INDENT",
                     "TRECHO-CLASSE-POSICAO"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pelo indent" in texto, texto
    assert "Trecho reexibido pelo left" in texto, texto
    assert "Trecho indent pequeno visivel" in texto, texto
    assert "Trecho left sem posicao visivel" in texto, texto
    assert "Trecho posicao normal visivel" in texto, texto
    assert "Trecho translate pequeno visivel" in texto, texto
