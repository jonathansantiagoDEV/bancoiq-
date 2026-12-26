"""S-256: alternativas 2 por linha (A+B / C+D / E) sumiam: a guarda de
_fix_options descartava divisao de exatamente 2 e a questao caia.
Referencia interna b) em prosa nao pode virar alternativa falsa."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.parsing import parse_questions

def _q(linhas_alts):
    return ("QUESTAO 1\nEnunciado da questao um com texto longo o bastante para valer.\n"
            + linhas_alts + "\nGabarito: D\n\n"
            "QUESTAO 2\nEnunciado da questao dois com texto longo o bastante para valer.\n"
            "A) um B) dois\nC) tres D) quatro\nE) cinco\nGabarito: B\n")

def test_dois_por_linha():
    r=parse_questions(_q("A) primeira B) segunda\nC) terceira D) quarta\nE) quinta"))
    assert r["found"]==2, r
    q=r["questions"][0]
    assert [q["options"][k] for k in "ABCDE"]==[
        "primeira","segunda","terceira","quarta","quinta"], q
    assert q["correct"]=="D"

def test_um_e_depois_pares_e_tres_mais_dois():
    r=parse_questions(_q("A) primeira\nB) segunda C) terceira\nD) quarta E) quinta"))
    q=r["questions"][0]
    assert q["options"]["b".upper()]=="segunda" and q["options"]["c".upper()]=="terceira", q
    assert q["options"]["d".upper()]=="quarta" and q["options"]["e".upper()]=="quinta", q
    r=parse_questions(_q("A) primeira B) segunda C) terceira\nD) quarta E) quinta"))
    q=r["questions"][0]
    assert q["options"]["d".upper()]=="quarta" and q["options"]["e".upper()]=="quinta", q

def test_referencia_interna_nao_quebra():
    r=parse_questions(_q("A) conforme a alinea b) do artigo citado\nB) segunda\nC) terceira\nD) quarta\nE) quinta"))
    q=r["questions"][0]
    assert q["options"]["a".upper()]=="conforme a alinea b) do artigo citado", q
    assert q["options"]["b".upper()]=="segunda" and q["correct"]=="D", q

def test_certo_errado_dois_por_linha():
    texto=("QUESTAO 1\nEnunciado da questao um com texto longo o bastante para valer.\n"
           "A) Certo B) Errado\nGabarito: A\n")
    r=parse_questions(texto)
    assert r["found"]==1, r
    assert r["questions"][0]["options"]["B"]=="Errado"

if __name__=="__main__":
    test_dois_por_linha(); test_um_e_depois_pares_e_tres_mais_dois()
    test_referencia_interna_nao_quebra(); test_certo_errado_dois_por_linha()
    print("s256 ok")
