"""S-798: clip-path com rect()/xywh() zerado
("clip-path:rect(0,0,0,0)", "clip-path:xywh(0 0 0 0)")
recorta o trecho a area zero, igual ao inset/circle do
S-732 e ao clip:rect classico do S-771; so essas formas
eram lidas e o trecho invisivel vazava para o texto da lei.
Recorte parcial e inline que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.recortado{clip-path:rect(0,0,0,0)}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="clip-path:rect(0,0,0,0)">TRECHO-RECT-ZERO nao aparece.</p>
<p style="clip-path:rect(0 0 0 0)">TRECHO-RECT-ESPACO nao aparece.</p>
<p class="recortado">TRECHO-RECT-CLASSE nao aparece.</p>
<p style="clip-path:xywh(0 0 0 0)">TRECHO-XYWH-ZERO nao aparece.</p>
<p class="recortado" style="clip-path:none">Trecho reexibido pelo inline.</p>
<p style="clip-path:rect(0,100px,100px,0)">Trecho recorte parcial visivel.</p>
<p style="clip-path:xywh(0 0 100px 100px)">Trecho xywh parcial visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_clip_path_rect_xywh_zero_some_e_visivel_fica():
    texto = html_to_text(_HTML)
    assert "TRECHO-RECT-ZERO" not in texto, texto
    assert "TRECHO-RECT-ESPACO" not in texto, texto
    assert "TRECHO-RECT-CLASSE" not in texto, texto
    assert "TRECHO-XYWH-ZERO" not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho recorte parcial visivel" in texto, texto
    assert "Trecho xywh parcial visivel" in texto, texto
