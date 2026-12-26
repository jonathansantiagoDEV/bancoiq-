import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from app.services.normalize import normalize_text
def test_certo_errado_com_pontuacao_divide():
    out=normalize_text("A) Certo. B) Errado.")
    assert out.splitlines()==["A) Certo.","B) Errado."], out
    out2=normalize_text("A) Certo, B) Errado,")
    assert out2.splitlines()==["A) Certo,","B) Errado,"], out2
