"""S-352: CSV de questoes (enunciado/alternativas/gabarito) voltava
found=0: .csv era lido como texto cru e o parser nao reconhecia
linha delimitada. A ingestao converte CSV com cabecalho conhecido
para o formato de texto do parser; sem gabarito, correct=None
(Curadoria), nunca inventado."""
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


def test_csv_ponto_e_virgula_colunas_por_alternativa():
    r = _parse(
        "enunciado;alternativa_a;alternativa_b;alternativa_c;"
        "alternativa_d;alternativa_e;gabarito\n"
        "Qual e a capital do Brasil?;Sao Paulo;Brasilia;Salvador;"
        "Recife;Fortaleza;B\n"
        "Quanto e dois mais dois?;Um;Dois;Tres;Quatro;Cinco;D\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "D"], r
    assert r["questions"][0]["options"]["B"] == "Brasilia", r


def test_csv_virgula_alternativas_juntas_e_sem_gabarito():
    r = _parse(
        'enunciado,alternativas,gabarito\n'
        '"Qual e a capital do Brasil, afinal?",'
        '"A) Sao Paulo | B) Brasilia | C) Salvador | D) Recife",\n'
        '"Quanto e dois mais dois?","Um | Dois | Tres | Quatro",D\n')
    assert r["found"] == 2, r
    # sem gabarito na linha: fica sem, nao chuta
    assert r["questions"][0]["correct"] is None, r
    assert r["questions"][1]["correct"] == "D", r
    assert r["questions"][0]["options"]["C"] == "Salvador", r


def test_csv_gabarito_invalido_nao_inventa():
    r = _parse(
        "pergunta;a;b;c;d;resposta_correta\n"
        "Qual e a capital do Brasil?;Sao Paulo;Brasilia;Salvador;"
        "Recife;Z\n")
    assert r["found"] == 1, r
    assert r["questions"][0]["correct"] is None, r


def test_csv_sem_cabecalho_conhecido_fica_texto_cru():
    # planilha qualquer nao vira questao forcada
    r = _parse("nome;idade\nMaria;30\nJoao;40\n")
    assert r["found"] == 0, r


def test_csv_numero_disciplina_e_comentario():
    r = _parse(
        "questao;enunciado;alternativa_a;alternativa_b;alternativa_c;"
        "alternativa_d;gabarito;disciplina;assunto;comentario\n"
        "7;Qual e a capital do Brasil?;Sao Paulo;Brasilia;Salvador;"
        "Recife;B;Geografia;Capitais;Brasilia e a capital federal.\n")
    assert r["found"] == 1, r
    q = r["questions"][0]
    assert q["number"] == 7 and q["correct"] == "B", q
    assert "capital do Brasil" in q["statement"], q
