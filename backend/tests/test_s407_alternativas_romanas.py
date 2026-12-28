"""S-407: alternativas I-V (romanas) nao eram reconhecidas; prova
inteira assim voltava found=0. Fallback como o numerico (S-382):
so quando o leitor normal nao acha nada, sequencia I..V completa."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.parsing import parse_questions

def _q(n, gab):
    return (f"QUESTÃO {n}\nEnunciado {n} sobre o tema proposto.\n"
            "I) primeira\nII) segunda\nIII) terceira\n"
            f"IV) quarta\nV) quinta\nGabarito: {gab}\n\n")

def test_romanas_com_gabarito_letra():
    r = parse_questions(_q(1, "B") + _q(2, "C"))
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "C"], r
    assert r["questions"][0]["options"] == {
        "A": "primeira", "B": "segunda", "C": "terceira",
        "D": "quarta", "E": "quinta"}, r

def test_romanas_com_gabarito_romano():
    r = parse_questions(_q(1, "II") + _q(2, "III"))
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "C"], r

def test_item_romano_no_enunciado_nao_desloca():
    # questao normal com itens I/II no enunciado segue normal
    r = parse_questions(
        "QUESTÃO 1\nConsidere os itens:\nI. primeiro item\n"
        "II. segundo item\nAssinale a correta.\n"
        "A) primeira\nB) segunda\nC) terceira\nD) quarta\n"
        "E) quinta\nGabarito: B\n")
    assert r["found"] == 1, r
    assert r["questions"][0]["correct"] == "B", r
    assert r["questions"][0]["options"]["A"] == "primeira", r

if __name__ == "__main__":
    test_romanas_com_gabarito_letra()
    test_romanas_com_gabarito_romano()
    test_item_romano_no_enunciado_nao_desloca()
    print("S-407 OK")
