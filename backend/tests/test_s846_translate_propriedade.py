"""S-846: trecho deslocado para fora da tela pela
propriedade individual ("translate:-9999px",
"translate:0 -9999px") renderiza invisivel igual ao
transform:translateX(-9999px) do S-834, mas so a forma
dentro do transform era lida e o trecho oculto vazava
para o texto da lei. Deslocamento pequeno e inline que
reexibe seguem visiveis; transform inline nao reexibe a
propriedade (as duas compoem).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.fora{translate:-9999px 0}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="translate:-9999px">TRECHO-TRANSLATE nao aparece.</p>
<p style="translate:0 -9999px">TRECHO-TRANSLATE-Y nao aparece.</p>
<p class="fora">TRECHO-CLASSE-TRANSLATE nao aparece.</p>
<p class="fora" style="translate:0">Trecho reexibido pelo translate.</p>
<p class="fora" style="transform:none">TRECHO-TRANSFORM-NAO-REEXIBE nao aparece.</p>
<p style="translate:-10px">Trecho translate pequeno visivel.</p>
<p style="translate:10px 20px">Trecho translate normal visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_translate_propriedade_fora_da_tela_some():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-TRANSLATE", "TRECHO-TRANSLATE-Y",
                     "TRECHO-CLASSE-TRANSLATE",
                     "TRECHO-TRANSFORM-NAO-REEXIBE"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pelo translate" in texto, texto
    assert "Trecho translate pequeno visivel" in texto, texto
    assert "Trecho translate normal visivel" in texto, texto
