"""S-810: clip-path inset com varios argumentos que somam o
recorte total ("inset(50% 0)", "inset(40% 0 60%)",
"inset(0 10% 0 90%)") e ellipse com o segundo raio zerado
("ellipse(50% 0)") renderizam invisivel igual ao inset de um
argumento do S-732, mas so essa forma era lida e o trecho
oculto vazava para o texto da lei. Recorte parcial e inline
que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.recortado{clip-path:inset(50% 0)}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="clip-path:inset(50% 0)">TRECHO-INSET-DOIS nao aparece.</p>
<p style="clip-path:inset(60% 10%)">TRECHO-INSET-VERTICAL nao aparece.</p>
<p style="clip-path:inset(40% 0 60%)">TRECHO-INSET-TRES nao aparece.</p>
<p style="clip-path:inset(0 10% 0 90%)">TRECHO-INSET-QUATRO nao aparece.</p>
<p class="recortado">TRECHO-INSET-CLASSE nao aparece.</p>
<p style="clip-path:ellipse(50% 0 at center)">TRECHO-ELLIPSE-SEGUNDO nao aparece.</p>
<p class="recortado" style="clip-path:none">Trecho reexibido pelo inline.</p>
<p style="clip-path:inset(40% 10%)">Trecho inset parcial visivel.</p>
<p style="clip-path:inset(30% 0 30%)">Trecho inset tres parcial visivel.</p>
<p style="clip-path:ellipse(50% 50% at center)">Trecho ellipse visivel.</p>
<p style="clip-path:inset(10% 0 60%)">Trecho inset assimetrico visivel.</p>
<p style="clip-path:inset(0 60% 0 10%)">Trecho inset lateral visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_inset_multiplo_e_ellipse_segundo_raio_somem():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-INSET-DOIS", "TRECHO-INSET-VERTICAL",
                     "TRECHO-INSET-TRES", "TRECHO-INSET-QUATRO",
                     "TRECHO-INSET-CLASSE", "TRECHO-ELLIPSE-SEGUNDO"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho inset parcial visivel" in texto, texto
    assert "Trecho inset tres parcial visivel" in texto, texto
    assert "Trecho ellipse visivel" in texto, texto
    assert "Trecho inset assimetrico visivel" in texto, texto
    assert "Trecho inset lateral visivel" in texto, texto
