"""S-771: clip:rect(0,0,0,0) com position:absolute/fixed (forma
classica de esconder trecho, anterior ao clip-path do S-732)
renderiza o trecho invisivel, mas so o clip-path era lido e o
trecho oculto vazava para o texto da lei. Recorte parcial e
inline que reexibe (clip:auto) seguem visiveis e ficam."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s771.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.recortado{position:absolute;clip:rect(0,0,0,0)}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="position:absolute;clip:rect(0,0,0,0)">TRECHO-CLIP-INLINE nao aparece.</p>
<p class="recortado">TRECHO-CLIP-CLASSE nao aparece.</p>
<p style="clip:rect(0px,0px,0px,0px);position:fixed">TRECHO-CLIP-FIXED nao aparece.</p>
<p class="recortado" style="position:absolute;clip:auto">Trecho reexibido pelo inline.</p>
<p style="position:absolute;clip:rect(0,100px,100px,0)">Trecho recorte parcial visivel.</p>
<p style="clip-path:inset(50%)">TRECHO-INSET-TOTAL ja era removido.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_clip_rect_zero_some_e_visivel_fica():
    texto = html_to_text(_HTML)
    assert "TRECHO-CLIP-INLINE" not in texto, texto
    assert "TRECHO-CLIP-CLASSE" not in texto, texto
    assert "TRECHO-CLIP-FIXED" not in texto, texto
    assert "TRECHO-INSET-TOTAL" not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho recorte parcial visivel" in texto, texto
