import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from app.services.normalize import normalize_text
def test_alineas_na_prosa_nao_viram_alternativas():
    txt=("QUESTAO 1\nEnunciado qualquer da questao.\n"
         "A) conforme a alinea b) do inciso I e a alinea c) do inciso II, o direito e garantido.\n"
         "B) o direito nao e garantido.\nC) o direito depende do caso.\n"
         "D) nada disso.\nE) tudo isso.")
    out=normalize_text(txt)
    assert "A) conforme a alinea b) do inciso I e a alinea c) do inciso II" in out
    assert out.count("\nB)") == 1 and out.count("\nC)") == 1
def test_inline_legitimo_segue_dividindo():
    out=normalize_text("A) um b) dois c) tres d) quatro e) cinco")
    assert "B) dois" in out and "E) cinco" in out
