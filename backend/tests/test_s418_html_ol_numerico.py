"""S-418: alternativas em <ol> numerico (padrao, sem type="a")
perdiam TODAS as questoes: o get_text jogava os itens sem numero
e o parser nao reconhecia (o S-396 so cobriu type="a"; em texto,
alternativa numerada ja e fallback do S-382). Lista numerada de
4-5 itens ganha o numero; com A-E depois, os itens numerados
ficam no enunciado como no original."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions


def _texto(html):
    p = Path(tempfile.mkdtemp()) / "prova.html"
    p.write_text(html, encoding="utf-8")
    return extract_text(p, ".html")


def test_ol_numerico_vira_alternativas():
    html = "<html><body>" + "".join(
        f"<p><strong>Questão {i}</strong> Enunciado da questao {i} "
        "sobre o tema proposto para analise?</p>"
        "<ol><li>primeira alternativa</li>"
        "<li>segunda alternativa</li><li>terceira alternativa</li>"
        "<li>quarta alternativa</li><li>quinta alternativa</li></ol>"
        "<p>Gabarito: B</p>" for i in range(1, 4)) + "</body></html>"
    r = parse_questions(_texto(html))
    assert r["found"] == 3, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 3, r
    assert r["questions"][0]["options"]["A"] == "primeira alternativa", r
    assert r["questions"][0]["options"]["E"] == "quinta alternativa", r


def test_ol_numerico_do_enunciado_com_a_e_fica_no_enunciado():
    html = "<html><body>" + "".join(
        f"<p>QUESTAO {i}. Considere os itens sobre o tema proposto "
        "para analise do candidato:</p>"
        "<ol><li>primeiro item do enunciado</li>"
        "<li>segundo item do enunciado</li>"
        "<li>terceiro item do enunciado</li>"
        "<li>quarto item do enunciado</li></ol>"
        "<p>Esta correto o que se afirma em</p>"
        "<p>A) primeira alternativa</p><p>B) segunda alternativa</p>"
        "<p>C) terceira alternativa</p><p>D) quarta alternativa</p>"
        "<p>E) quinta alternativa</p><p>Gabarito: B</p>"
        for i in range(1, 4)) + "</body></html>"
    r = parse_questions(_texto(html))
    assert r["found"] == 3, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 3, r
    assert r["questions"][0]["options"]["A"] == "primeira alternativa", r
    assert "primeiro item" in r["questions"][0]["statement"], r
