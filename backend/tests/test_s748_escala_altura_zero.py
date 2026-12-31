"""S-748: transform:scale(1,0) (e scale3d(1,0,1)) achata o
trecho a altura zero -- invisivel igual ao scale(0) do S-708 --
mas so o primeiro argumento zerado era lido e o trecho oculto
vazava para o texto da lei. Escala parcial e z zerado seguem
visiveis e ficam."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.lei_seca import html_to_text  # noqa: E402

_HTML = """<html><head><style>.achatado{transform:scale(1,0)}</style></head>
<body>
<p>Art. 5o Todos sao iguais perante a lei, sem distincao de qualquer natureza.</p>
<p style="transform:scale(1,0)">TRECHO-ACHATADO-INLINE nao aparece na pagina.</p>
<p class="achatado">TRECHO-ACHATADO-CLASSE nao aparece na pagina.</p>
<p style="transform:scale3d(1,0,1)">TRECHO-ACHATADO-3D nao aparece na pagina.</p>
<p class="achatado" style="transform:scale(1,1)">Trecho reexibido pelo inline.</p>
<p style="transform:scale(1,0.5)">Trecho parcial com metade da altura.</p>
<p style="transform:scale3d(1,1,0)">Trecho visivel so com o z zerado.</p>
<p style="transform:scale(0,1)">TRECHO-LARGURA-ZERO ja era removido.</p>
<p>Art. 6o Sao direitos sociais a educacao, a saude e a alimentacao.</p>
</body></html>"""


def test_altura_zero_some_e_visivel_fica():
    texto = html_to_text(_HTML)
    assert "TRECHO-ACHATADO-INLINE" not in texto, texto
    assert "TRECHO-ACHATADO-CLASSE" not in texto, texto
    assert "TRECHO-ACHATADO-3D" not in texto, texto
    assert "TRECHO-LARGURA-ZERO" not in texto, texto
    assert "Trecho reexibido pelo inline" in texto, texto
    assert "Trecho parcial com metade da altura" in texto, texto
    assert "Trecho visivel so com o z zerado" in texto, texto
