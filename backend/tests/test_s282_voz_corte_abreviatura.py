import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import leitura_voz as voz

def test_corte_nao_parte_palavra_nem_frase():
    t = voz.preparar_texto("Frase completa de estudo. " * 400)
    assert len(t) <= voz.MAX_CHARS
    assert t.endswith("estudo."), t[-40:]

def test_abreviaturas_juridicas():
    t = voz.preparar_texto("Art. 5º, § único, inc. III, alínea b, fls. 10.")
    assert "parágrafo único" in t, t
    assert "inciso III" in t, t
    assert "folhas 10" in t, t
