import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.normalize import normalize_text

def test_inline_com_traco_divide():
    out = normalize_text("A) um B - dois C - tres D - quatro")
    assert out.splitlines() == ["A) um", "B) dois", "C) tres", "D) quatro"], out

def test_hifen_quebra_maiuscula_junta():
    assert "CONSTITUCIONAL" in normalize_text("CONSTI-\nTUCIONAL")
    assert "constitucional" in normalize_text("consti-\ntucional")
