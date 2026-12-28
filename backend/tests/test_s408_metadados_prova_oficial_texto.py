"""S-408: prova_oficial='false'/'nao' (texto) era truthy e etiquetava
material como oficial_fcc; fonte inedita/material + prova_oficial
tambem gravava prova_oficial=True contraditorio."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.metadados import montar_metadados

def test_texto_falso_nao_e_oficial():
    for v in ("false", "nao", "não", "0", "no", ""):
        m = montar_metadados(prova_oficial=v)
        assert m["prova_oficial"] is False and m["fonte"] == "", (v, m)

def test_texto_verdadeiro_e_oficial():
    for v in ("true", "sim", "1", True):
        m = montar_metadados(prova_oficial=v)
        assert m["prova_oficial"] is True and m["fonte"] == "oficial_fcc", (v, m)

def test_fonte_nao_oficial_manda():
    for fonte in ("inedita", "material"):
        m = montar_metadados(fonte=fonte, prova_oficial=True)
        assert m["prova_oficial"] is False, m

if __name__ == "__main__":
    test_texto_falso_nao_e_oficial(); test_texto_verdadeiro_e_oficial()
    test_fonte_nao_oficial_manda(); print("S-408 OK")
