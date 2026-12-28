"""S-335: _loads perdia o JSON valido quando a IA escrevia texto
depois dele (json.loads falhava e o corte nao recuperava)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ai_extract import _loads

def test_texto_apos_json():
    out = _loads('{"questions": [{"statement": "q1"}], "answer_key": {"1": "B"}}\n'
                 'Espero ter ajudado! Qualquer duvida, chame.')
    assert out["questions"][0]["statement"] == "q1", out
    assert out["answer_key"] == {"1": "B"}, out

def test_texto_antes_e_depois():
    out = _loads('Segue o resultado:\n{"questions": [], "answer_key": {}}\nFim.')
    assert out == {"questions": [], "answer_key": {}}, out
