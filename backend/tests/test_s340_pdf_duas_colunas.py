"""S-340: PDF em 2 colunas — get_text(sort=True) ordena por y e
intercala as colunas linha a linha; o parser funde as questoes e
perde metade. A extracao tem de ler a coluna esquerda inteira e
depois a direita (titulo que atravessa a pagina vem antes)."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions

Q1 = ["1. Primeira questao sobre o tema alfa apresentado aqui:",
      "A) alternativa alfa um", "B) alternativa alfa dois",
      "C) alternativa alfa tres", "D) alternativa alfa quatro",
      "E) alternativa alfa cinco", "Gabarito: B"]
Q2 = ["2. Segunda questao sobre o tema beta apresentado aqui:",
      "A) alternativa beta um", "B) alternativa beta dois",
      "C) alternativa beta tres", "D) alternativa beta quatro",
      "E) alternativa beta cinco", "Gabarito: D"]


def _pdf_duas_colunas(titulo=False):
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    if titulo:
        page.insert_text((40, 40), "PROVA OBJETIVA - CONHECIMENTOS GERAIS",
                         fontsize=13)
    for i, (a, b) in enumerate(zip(Q1, Q2)):
        y = 90 + i * 22
        page.insert_text((40, y), a, fontsize=10)
        page.insert_text((330, y), b, fontsize=10)
    caminho = Path(tempfile.mkdtemp()) / "duas_colunas.pdf"
    doc.save(caminho)
    return caminho


def test_duas_colunas_nao_intercala():
    texto = extract_text(_pdf_duas_colunas(), ".pdf", ocr=False)
    # coluna esquerda inteira antes da direita
    assert texto.index("tema alfa") < texto.index("alternativa alfa cinco")
    assert texto.index("alternativa alfa cinco") < texto.index("tema beta"), texto
    res = parse_questions(texto)
    assert res["found"] == 2, (texto, res)
    q1, q2 = res["questions"]
    assert "alfa" in q1["statement"] and q1["correct"] == "B", q1
    assert "beta" in q2["statement"] and q2["correct"] == "D", q2
    assert all("alfa" in q1["options"][L] for L in "ABCDE"), q1
    assert all("beta" in q2["options"][L] for L in "ABCDE"), q2


def test_duas_colunas_com_titulo_que_atravessa():
    texto = extract_text(_pdf_duas_colunas(titulo=True), ".pdf", ocr=False)
    assert texto.index("PROVA OBJETIVA") < texto.index("tema alfa"), texto
    assert texto.index("alternativa alfa cinco") < texto.index("tema beta"), texto
    assert parse_questions(texto)["found"] == 2, texto


def test_coluna_unica_mantem_ordem():
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    for i, linha in enumerate(Q1 + Q2):
        page.insert_text((40, 90 + i * 22), linha, fontsize=10)
    caminho = Path(tempfile.mkdtemp()) / "uma_coluna.pdf"
    doc.save(caminho)
    texto = extract_text(caminho, ".pdf", ocr=False)
    assert texto.index("tema alfa") < texto.index("tema beta"), texto
    assert parse_questions(texto)["found"] == 2, texto
