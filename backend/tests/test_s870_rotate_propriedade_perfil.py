"""S-870: trecho virado de perfil pela propriedade
individual ("rotate:x 90deg" / "rotate:y -90deg", inclusive
por classe da folha <style>) renderiza invisivel -- o plano
fica perpendicular a tela, igual ao transform:rotateX(90deg)
do S-858 -- mas so a forma dentro do transform era lida e o
trecho oculto vazava para o texto da lei. Giro no plano
("rotate:90deg", "rotate:z 90deg"), inclinacao parcial
("rotate:x 45deg") e inline que reexibe a mesma propriedade
seguem visiveis; inline de outra propriedade (transform)
nao reexibe, pois as duas compoem.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>
.virado{rotate:x 90deg}
</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="rotate:x 90deg">TRECHO-ROTATE-X nao aparece.</p>
<p style="rotate:y -90deg">TRECHO-ROTATE-Y nao aparece.</p>
<p class="virado">TRECHO-CLASSE-ROTATE nao aparece.</p>
<p class="virado" style="rotate:none">Trecho reexibido pelo rotate.</p>
<p class="virado" style="transform:none">TRECHO-TRANSFORM-NAO-REEXIBE nao aparece.</p>
<p style="rotate:x 45deg">Trecho inclinado visivel.</p>
<p style="rotate:90deg">Trecho girado no plano visivel.</p>
<p style="rotate:z 90deg">Trecho girado no eixo z visivel.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_rotate_propriedade_perfil_some():
    texto = html_to_text(_HTML)
    for marcador in ("TRECHO-ROTATE-X", "TRECHO-ROTATE-Y",
                     "TRECHO-CLASSE-ROTATE",
                     "TRECHO-TRANSFORM-NAO-REEXIBE"):
        assert marcador not in texto, texto
    assert "Trecho reexibido pelo rotate" in texto, texto
    assert "Trecho inclinado visivel" in texto, texto
    assert "Trecho girado no plano visivel" in texto, texto
    assert "Trecho girado no eixo z visivel" in texto, texto
