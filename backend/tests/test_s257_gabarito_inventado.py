"""S-257 GRAVE: frase sob titulo GABARITO ("questoes de 1 a 20...")
virava gabarito inventado (1=A) e sobrescrevia o inline real; idem
extract_key de arquivo separado. Tabela densa legitima segue lendo."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

def test_frase_sob_titulo_nao_inventa_nem_sobrescreve():
    texto=""
    for n,g in [(1,"C"),(21,"D"),(41,"E")]:
        texto+=(f"QUESTAO {n}\nEnunciado da questao {n} com texto longo o bastante.\n"
                "A) um\nB) dois\nC) tres\nD) quatro\nE) cinco\n"
                f"Gabarito: {g}\n\n")
    texto+=("GABARITO\nAs questoes de 1 a 20 sao de conhecimentos gerais,\n"
            "de 21 a 40 de especificos e de 41 a 60 de legislacao.\n")
    r=parse_questions(texto)
    got={q["number"]:q["correct"] for q in r["questions"]}
    assert got=={1:"C",21:"D",41:"E"}, got

def test_extract_key_frase_nao_inventa():
    assert extract_key("As questoes de 1 a 20 sao de conhecimentos gerais.")=={}
    assert extract_key("GABARITO\nForam anuladas as questoes 2 e 5 e tambem 9 e 12 do certame.")=={}

def test_tabela_legitima_segue():
    assert extract_key("GABARITO\n1-B 2-C 3-D 4-E 5-A")=={1:"B",2:"C",3:"D",4:"E",5:"A"}
    assert extract_key("1 B 2 C 3 D")=={1:"B",2:"C",3:"D"}
    assert extract_key("Questao 1: B\nQuestao 2: C\nQuestao 3: D")=={1:"B",2:"C",3:"D"}
    assert extract_key("1 CERTO 2 ERRADO 3 CERTO")=={1:"CERTO",2:"ERRADO",3:"CERTO"}

if __name__=="__main__":
    test_frase_sob_titulo_nao_inventa_nem_sobrescreve()
    test_extract_key_frase_nao_inventa(); test_tabela_legitima_segue()
    print("s257 ok")
