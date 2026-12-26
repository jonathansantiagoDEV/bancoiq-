"""S-255: trecho com filhos era entregue sem os filhos no extract:
incisos sem alineas, paragrafos sem inciso/alinea, paragrafo singular
sem seu inciso. Quem seleciona o pai quer o trecho inteiro dele."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.questoes_geradas import extract_selected

LEI=("Art. 5 Caput cinco.\nI - inciso um;\nII - inciso dois:\n"
     "a) alinea a do dois;\nb) alinea b do dois.\n"
     "\u00a7 1 Paragrafo um:\nI - inciso do paragrafo:\na) alinea do paragrafo.\n"
     "\u00a7 2 Paragrafo dois.\nArt. 6 Caput seis.\n")

def test_incisos_levam_alineas():
    trecho,_,_=extract_selected(LEI,"5 incisos")
    assert "alinea a do dois" in trecho and "alinea b do dois" in trecho, trecho

def test_paragrafos_levam_filhos():
    trecho,_,_=extract_selected(LEI,"5 paragrafos")
    assert "inciso do paragrafo" in trecho and "alinea do paragrafo" in trecho, trecho
    assert "Paragrafo dois" in trecho

def test_paragrafo_singular_leva_filhos_sem_invadir_o_proximo():
    trecho,_,_=extract_selected(LEI,"5 \u00a7 1")
    assert "inciso do paragrafo" in trecho and "alinea do paragrafo" in trecho, trecho
    assert "Paragrafo dois" not in trecho and "Caput seis" not in trecho

if __name__=="__main__":
    test_incisos_levam_alineas(); test_paragrafos_levam_filhos()
    test_paragrafo_singular_leva_filhos_sem_invadir_o_proximo()
    print("s255 ok")
