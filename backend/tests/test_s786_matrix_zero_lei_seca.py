"""S-786: transform:matrix(...) com eixo zerado (matrix(0,0,0,0,
0,0), matrix(1,0,0,0,0,0), matrix(0,0,0,1,0,0)) renderiza o
trecho achatado a area zero, igual ao scale(0) do S-708; so a
forma scale era lida e o trecho invisivel vazava para o texto
da lei. Identidade, rotacao e inline que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.achatado{transform:matrix(1,0,0,0,0,0)}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="transform:matrix(0,0,0,0,0,0)">TRECHO-MATRIX-ZERO nao aparece.</p>
<p class="achatado">TRECHO-MATRIX-CLASSE nao aparece.</p>
<p style="transform:matrix(0,0,0,1,0,0)">TRECHO-MATRIX-X nao aparece.</p>
<p class="achatado" style="transform:none">Trecho reexibido pelo inline.</p>
<p style="transform:matrix(1,0,0,1,0,0)">Trecho identidade visivel.</p>
<p style="transform:matrix(0,1,-1,0,0,0)">Trecho rotacionado visivel.</p>
<p style="transform:scale(0.5)">Trecho escala parcial visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_matrix_eixo_zero_some_e_visivel_fica():
    texto = html_to_text(_HTML)
    assert "TRECHO-MATRIX-ZERO" not in texto, texto
    assert "TRECHO-MATRIX-CLASSE" not in texto, texto
    assert "TRECHO-MATRIX-X" not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho identidade visivel" in texto, texto
    assert "Trecho rotacionado visivel" in texto, texto
    assert "Trecho escala parcial visivel" in texto, texto
