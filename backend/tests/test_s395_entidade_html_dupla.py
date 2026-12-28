"""S-395: entidade HTML na importacao de texto. Simples
(&sect;, &nbsp;, &amp;) vazava crua no enunciado, grudando
palavras (&nbsp;). Dupla (&amp;sect;) idem. Mas decodificar
demais tambem corrompe: &amp;amp; e o texto literal "&amp;"
(uma camada), &amp;lt; e "&lt;", nao "<". So a segunda camada
tipografica inequivoca (&sect;/&nbsp;/acentos) resolve."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _enunciado(trecho):
    r = parse_questions(
        f"QUESTÃO 1\nEnunciado {trecho} na lei vigente do pais?\n"
        f"{_OPTS}Gabarito: B\n")
    assert r["found"] == 1, r
    return r["questions"][0]["statement"]


def test_entidade_simples_decodifica():
    st = _enunciado("do &sect; 2&ordm; &amp; do art. 5&ordm;")
    assert "§ 2º & do art. 5º" in st, st
    assert "&sect;" not in st and "&amp;" not in st, st


def test_nbsp_nao_gruda_palavras():
    st = _enunciado("sobre&nbsp;a&nbsp;lei")
    assert "sobre a lei" in st, st
    assert "&nbsp;" not in st, st


def test_dupla_tipografica_resolve():
    st = _enunciado("do &amp;sect; 2 e do &amp;#167; 3")
    assert "§ 2" in st and "§ 3" in st, st
    assert "&sect;" not in st and "&#167;" not in st, st


def test_dupla_literal_nao_decodifica_demais():
    st = _enunciado("sobre &amp;amp; e &amp;lt;simbolo&amp;gt;")
    assert "&amp;" in st, st
    assert "&lt;simbolo&gt;" in st, st


def test_html_to_text_dupla_tipografica_e_literal():
    import os
    os.environ.setdefault("DATABASE_URL", "sqlite://")
    from app.services.lei_seca import html_to_text
    texto = html_to_text(
        "<body><p>Art. 1 &amp;sect; 2 &amp;amp; &amp;lt;tag&amp;gt;"
        " vigente.</p></body>")
    assert "§ 2" in texto, texto
    assert "&amp;" in texto and "&lt;tag&gt;" in texto, texto
