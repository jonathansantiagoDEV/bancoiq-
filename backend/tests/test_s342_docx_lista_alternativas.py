"""S-342: DOCX com alternativas em lista automatica de letras
(a) b) c)...): opt_count nunca zerava quando o enunciado nao era
lista decimal (ex.: "1. ..." digitado), entao so a 1a questao
ganhava letras A-E e as demais ficavam sem marcador."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _numeracao_letras(doc, num_id=7):
    """Registra lista lowerLetter com o numId dado (como o Word faz)."""
    numbering = doc.part.numbering_part.element
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), str(100 + num_id))
    lvl = OxmlElement("w:lvl")
    lvl.set(qn("w:ilvl"), "0")
    fmt = OxmlElement("w:numFmt")
    fmt.set(qn("w:val"), "lowerLetter")
    lvl.append(fmt)
    abstract.append(lvl)
    numbering.append(abstract)
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(num_id))
    ref = OxmlElement("w:abstractNumId")
    ref.set(qn("w:val"), str(100 + num_id))
    num.append(ref)
    numbering.append(num)


def _item_lista(doc, texto, num_id=7):
    p = doc.add_paragraph(texto)
    pPr = p._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    nid = OxmlElement("w:numId")
    nid.set(qn("w:val"), str(num_id))
    numPr.append(ilvl)
    numPr.append(nid)
    pPr.append(numPr)
    return p


def _salvar(doc):
    caminho = Path(tempfile.mkdtemp()) / "lista.docx"
    doc.save(caminho)
    return extract_text(caminho, ".docx")


def test_todas_as_questoes_ganham_letras():
    doc = Document()
    _numeracao_letras(doc)
    for n in (1, 2, 3):
        doc.add_paragraph(
            f"{n}. Enunciado da questao {n} sobre o tema tratado aqui:")
        for i in range(5):
            _item_lista(doc, f"alternativa {i + 1} da questao {n}")
        doc.add_paragraph(f"Gabarito: {'ABC'[n - 1]}")
    texto = _salvar(doc)
    assert texto.count("A) alternativa 1") == 3, texto
    assert texto.count("E) alternativa 5") == 3, texto
    res = parse_questions(texto)
    assert res["found"] == 3, (texto, res)
    assert [q["correct"] for q in res["questions"]] == ["A", "B", "C"], res
    for q in res["questions"]:
        assert all(q["options"][L] for L in "ABCDE"), q


def test_lista_nova_por_questao_tambem_reinicia():
    # Word cria numId novo ao reiniciar a lista; enunciado digitado.
    doc = Document()
    for n, num_id in ((1, 7), (2, 8)):
        _numeracao_letras(doc, num_id)
        doc.add_paragraph(
            f"{n}. Enunciado da questao {n} sobre o tema tratado aqui:")
        for i in range(4):
            _item_lista(doc, f"alternativa {i + 1} da questao {n}", num_id)
    texto = _salvar(doc)
    assert texto.count("A) alternativa 1") == 2, texto
    assert parse_questions(texto)["found"] == 2, texto
