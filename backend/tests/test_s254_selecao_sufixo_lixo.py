"""S-254: sufixo real (inciso I-A, paragrafo 1-A) e token lixo eram
descartados em silencio e a selecao virava o artigo inteiro. Sufixo
casa o trecho certo; lixo vira erro visivel (padrao S-238)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.questoes_geradas import extract_selected

LEI=("Art. 5 Caput cinco.\nI - inciso um;\nI-A - inciso um a;\nII - inciso dois.\n"
     "\u00a7 1 Paragrafo um.\n\u00a7 1-A Paragrafo um a.\nArt. 6 Caput seis.\n")

def test_sufixo_inciso_e_paragrafo():
    trecho,labels,missing=extract_selected(LEI,"5 I-A")
    assert "inciso um a" in trecho and "inciso um;" not in trecho, trecho
    assert missing==[]
    trecho,labels,missing=extract_selected(LEI,"5 \u00a7 1-A")
    assert "Paragrafo um a" in trecho and trecho.count("Paragrafo um")==1, trecho
    trecho,_,_=extract_selected(LEI,"5 \u00a7 1")
    assert "Paragrafo um." in trecho and "Paragrafo um a" not in trecho, trecho

def test_lixo_erro_visivel():
    for sel in ["5 xyz","5 caput lixo","5 123abc","xyz","5-A-B"]:
        try:
            extract_selected(LEI,sel)
        except ValueError:
            continue
        raise AssertionError(f"{sel!r} nao levantou erro")

def test_valida_intacta():
    trecho,labels,missing=extract_selected(LEI,"5 I-II, 6")
    assert "inciso um;" in trecho and "Caput seis" in trecho and missing==[]

if __name__=="__main__":
    test_sufixo_inciso_e_paragrafo(); test_lixo_erro_visivel(); test_valida_intacta()
    print("s254 ok")
