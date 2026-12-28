"""S-406: gabarito na mesma linha da alternativa E vazava grudado
nela e o correct ficava None."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.parsing import parse_questions

_OPTS = ("A) primeira\nB) segunda\nC) terceira\nD) quarta\n")

def test_gabarito_apos_e():
    r = parse_questions(
        f"QUESTÃO 1\nEnunciado um.\n{_OPTS}E) quinta Gabarito: B\n\n"
        f"QUESTÃO 2\nEnunciado dois.\n{_OPTS}E) quinta. Gabarito: C\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "C"], r
    assert r["questions"][0]["options"]["E"] == "quinta", r
    assert r["questions"][1]["options"]["E"] == "quinta.", r

def test_mencao_sem_separador_nao_inventa():
    r = parse_questions(
        f"QUESTÃO 1\nEnunciado um.\n{_OPTS}"
        "E) o gabarito da prova anterior era outro\n")
    assert r["found"] == 1 and r["questions"][0]["correct"] is None, r

if __name__ == "__main__":
    test_gabarito_apos_e(); test_mencao_sem_separador_nao_inventa()
    print("S-406 OK")
