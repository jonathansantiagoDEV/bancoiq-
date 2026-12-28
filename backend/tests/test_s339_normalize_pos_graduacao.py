"""S-339: palavra composta quebrada no hifen ("pos-\\ngraduacao")
era colada sem hifen virando "posgraduacao"."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.normalize import normalize_text

def test_composta_mantem_hifen():
    out = normalize_text("curso de pós-\ngraduação e pré-\nrequisito")
    assert "pós-graduação" in out, out
    assert "pré-requisito" in out, out

def test_quebra_comum_cola():
    out = normalize_text("direito consti-\ntucional brasileiro")
    assert "constitucional" in out, out
