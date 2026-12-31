"""S-858: trecho virado de perfil ("transform:rotateX(90deg)"
/ "rotateY(90deg)", inclusive por classe da folha <style>)
renderiza invisivel -- o plano fica perpendicular a tela e
a projecao tem altura/largura zero, igual a escala zero do
S-708 -- mas so a forma scale era lida e o trecho oculto
vazava para o texto da lei. Inclinacao parcial (45deg), giro
no plano (rotate(90deg), texto de lado mas legivel) e inline
que reexibe seguem visiveis.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.virado{transform:rotateX(90deg)}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="transform:rotateX(90deg)">TRECHO-ROTATE-X nao aparece.</p>
<p style="transform:rotateY(90deg)">TRECHO-ROTATE-Y nao aparece.</p>
<p class="virado">TRECHO-CLASSE-ROTATE nao aparece.</p>
<p class="virado" style="transform:none">Trecho reexibido pelo transform.</p>
<p style="transform:rotateX(45deg)">Trecho inclinado visivel.</p>
<p style="transform:rotate(90deg)">Trecho girado no plano visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_rotate_xy_90_some():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-ROTATE-X", "TRECHO-ROTATE-Y",
                     "TRECHO-CLASSE-ROTATE"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pelo transform" in texto, texto
    assert "Trecho inclinado visivel" in texto, texto
    assert "Trecho girado no plano visivel" in texto, texto
