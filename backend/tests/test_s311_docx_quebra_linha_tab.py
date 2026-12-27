"""S-311: DOCX com w:br/w:cr/w:tab internos ao paragrafo perdia as
quebras ("".join so de w:t): alternativas colavam e o parse achava
0 questoes. O mesmo valia para celula de tabela.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document
from docx.oxml import OxmlElement

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions


def _run(paragrafo, texto, quebra=None):
    """Acrescenta run com texto e, opcionalmente, w:br/w:cr/w:tab depois."""
    run = paragrafo.add_run(texto)
    if quebra:
        run._r.append(OxmlElement(f"w:{quebra}"))
    return run


def test_docx_br_interno_separa_alternativas():
    doc = Document()
    p = doc.add_paragraph()
    _run(p, "1. Julgue o item a seguir acerca do tema apresentado "
            "neste enunciado da questao:", "br")
    for letra in "ABCDE":
        _run(p, f"{letra}) alternativa {letra} do item", "br")
    _run(p, "Gabarito: C")
    caminho = Path(tempfile.mkdtemp()) / "questoes.docx"
    doc.save(caminho)

    texto = extract_text(caminho, ".docx")
    assert "A) alternativa A do item\nB) alternativa B do item" in texto, texto
    res = parse_questions(texto)
    assert res["found"] == 1, (texto, res)
    q = res["questions"][0]
    assert all(q["options"][L] for L in "ABCDE"), q
    assert q["correct"] == "C", q


def test_docx_cr_e_tab_viram_separadores():
    doc = Document()
    p = doc.add_paragraph()
    _run(p, "primeira parte", "cr")
    _run(p, "segunda parte", "tab")
    _run(p, "terceira parte")
    caminho = Path(tempfile.mkdtemp()) / "separadores.docx"
    doc.save(caminho)

    texto = extract_text(caminho, ".docx")
    assert "primeira parte\nsegunda parte\tterceira parte" in texto, repr(texto)


def test_docx_celula_br_e_tab():
    doc = Document()
    tabela = doc.add_table(rows=1, cols=1)
    p = tabela.cell(0, 0).paragraphs[0]
    _run(p, "linha um", "br")
    _run(p, "coluna um", "tab")
    _run(p, "coluna dois")
    caminho = Path(tempfile.mkdtemp()) / "tabela.docx"
    doc.save(caminho)

    texto = extract_text(caminho, ".docx")
    assert "linha um\ncoluna um\tcoluna dois" in texto, repr(texto)
