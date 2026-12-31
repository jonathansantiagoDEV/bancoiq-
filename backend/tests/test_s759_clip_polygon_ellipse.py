"""S-759: clip-path de recorte total nas outras formas --
polygon so com coordenadas zero (area zero) e ellipse com raio
zero -- tambem renderiza o trecho invisivel igual ao
inset(>=50%)/circle(0) do S-732, mas so essas duas formas eram
lidas e o trecho oculto vazava para o texto da lei. Recorte
parcial (triangulo, ellipse com raios) segue visivel e fica."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s759.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>.recortado{clip-path:polygon(0 0, 0 0, 0 0)}</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="clip-path:polygon(0 0, 0 0, 0 0)">TRECHO-POLYGON-INLINE nao aparece.</p>
<p class="recortado">TRECHO-POLYGON-CLASSE nao aparece.</p>
<p style="clip-path:ellipse(0 0 at 50% 50%)">TRECHO-ELLIPSE-ZERO nao aparece.</p>
<p style="clip-path:ellipse(0% 50% at center)">TRECHO-ELLIPSE-RAIO-ZERO nao aparece.</p>
<p class="recortado" style="clip-path:none">Trecho reexibido pelo inline.</p>
<p style="clip-path:polygon(0 0, 100% 0, 0 100%)">Trecho triangulo visivel.</p>
<p style="clip-path:ellipse(50% 50% at center)">Trecho ellipse visivel.</p>
<p style="clip-path:inset(50%)">TRECHO-INSET-TOTAL ja era removido.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_clip_degenerado_some_e_visivel_fica():
    texto = html_to_text(_HTML)
    assert "TRECHO-POLYGON-INLINE" not in texto, texto
    assert "TRECHO-POLYGON-CLASSE" not in texto, texto
    assert "TRECHO-ELLIPSE-ZERO" not in texto, texto
    assert "TRECHO-ELLIPSE-RAIO-ZERO" not in texto, texto
    assert "TRECHO-INSET-TOTAL" not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho triangulo visivel" in texto, texto
    assert "Trecho ellipse visivel" in texto, texto
