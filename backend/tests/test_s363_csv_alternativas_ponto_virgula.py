"""S-363: CSV (delimitador virgula) com alternativas juntas separadas
por ponto e virgula ("A) x; B) y; C) z") voltava cru e found=0.
E gabarito como texto exato presente em DUAS alternativas
escolhia a primeira letra em silencio (gabarito ambiguo vira
inventado): ambiguo fica sem gabarito, para a Curadoria."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions


def _parse(conteudo, nome="questoes.csv"):
    p = Path(tempfile.mkdtemp()) / nome
    p.write_text(conteudo, encoding="utf-8")
    return parse_questions(extract_text(p, p.suffix))


def test_csv_alternativas_juntas_ponto_e_virgula():
    r = _parse(
        'enunciado,alternativas,gabarito\n'
        '"Qual e a capital do Brasil, afinal?",'
        '"A) Sao Paulo; B) Brasilia; C) Salvador; D) Recife",B\n'
        '"Quanto e dois mais dois, afinal?",'
        '"Um; Dois; Tres; Quatro",D\n')
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "D"], r
    assert r["questions"][0]["options"]["B"] == "Brasilia", r
    assert r["questions"][1]["options"]["D"] == "Quatro", r


def test_csv_gabarito_texto_duplicado_nao_inventa():
    r = _parse(
        "enunciado,alternativa_a,alternativa_b,alternativa_c,gabarito\n"
        "Qual e o prazo do recurso previsto em lei?,"
        "10 dias,20 dias,10 dias,10 dias\n"
        "Qual e o prazo da contestacao previsto em lei?,"
        "5 dias,15 dias,30 dias,15 dias\n")
    assert r["found"] == 2, r
    # "10 dias" esta em A e C: ambiguo, sem gabarito (Curadoria)
    assert r["questions"][0]["correct"] is None, r
    # texto unico continua valendo como gabarito
    assert r["questions"][1]["correct"] == "B", r
