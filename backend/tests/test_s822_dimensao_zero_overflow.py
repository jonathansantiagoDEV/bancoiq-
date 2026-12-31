"""S-822: dimensao zerada com overflow escondido
("height:0;overflow:hidden", "max-height:0px;overflow-y:hidden",
"width:0;overflow-x:hidden", forma classica de trecho
recolhido) renderiza invisivel igual ao clip total, mas so
display/visibility/opacity/clip eram lidos e o trecho oculto
vazava para o texto da lei. Dimensao zero sem overflow (o
conteudo vaza e aparece) e inline que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.recolhido{height:0;overflow:hidden}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="height:0;overflow:hidden">TRECHO-ALTURA-ZERO nao aparece.</p>
<p style="max-height:0px;overflow-y:hidden">TRECHO-MAX-ALTURA nao aparece.</p>
<p style="width:0;overflow-x:hidden">TRECHO-LARGURA-ZERO nao aparece.</p>
<p class="recolhido">TRECHO-CLASSE nao aparece.</p>
<p class="recolhido" style="height:auto">Trecho reexibido pela altura.</p>
<p class="recolhido" style="overflow:visible">Trecho reexibido pelo overflow.</p>
<p style="height:0">Trecho altura zero sem overflow visivel.</p>
<p style="height:10px;overflow:hidden">Trecho altura parcial visivel.</p>
<p style="height:0;overflow-x:hidden">Trecho so overflow lateral visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_dimensao_zero_com_overflow_some():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-ALTURA-ZERO", "TRECHO-MAX-ALTURA",
                     "TRECHO-LARGURA-ZERO", "TRECHO-CLASSE"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pela altura" in texto, texto
    assert "Trecho reexibido pelo overflow" in texto, texto
    assert "Trecho altura zero sem overflow visivel" in texto, texto
    assert "Trecho altura parcial visivel" in texto, texto
    assert "Trecho so overflow lateral visivel" in texto, texto
