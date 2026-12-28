"""S-353: gabarito HTML em tabela vertical (uma linha por questao,
<td>1</td><td>B</td>) nao era reconhecido: get_text punha numero e
letra em linhas separadas. Linha de tabela vira "1 | B" e tabela em
contexto de gabarito vira pares; tabela comum do enunciado nao
vira gabarito (S-325)."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.ingestion import extract_text
from app.services.parsing import parse_questions


def _texto(html):
    p = Path(tempfile.mkdtemp()) / "prova.html"
    p.write_text(html, encoding="utf-8")
    return extract_text(p, ".html")


def _questoes(n=4, inline=False):
    out = []
    for i in range(1, n + 1):
        out.append(
            f"<p>QUESTAO {i}. Enunciado da questao {i} sobre o tema "
            "proposto para analise do candidato.</p>"
            "<p>A) primeira alternativa</p><p>B) segunda alternativa</p>"
            "<p>C) terceira alternativa</p><p>D) quarta alternativa</p>"
            "<p>E) quinta alternativa</p>")
        if inline:
            out.append("<p>Gabarito: B</p>")
    return "".join(out)


_ROWS = "".join(f"<tr><td>{i}</td><td>{l}</td></tr>"
                for i, l in enumerate("BCDA", 1))


def test_tabela_vertical_apos_titulo_gabarito():
    html = (f"<html><body>{_questoes()}<h2>Gabarito</h2>"
            f"<table>{_ROWS}</table></body></html>")
    r = parse_questions(_texto(html))
    assert r["found"] == 4, r
    assert [q["correct"] for q in r["questions"]] == list("BCDA"), r


def test_tabela_vertical_gabarito_comentado_e_arquivo_separado():
    html = (f"<html><body><h2>Gabarito comentado</h2>"
            f"<table><tr><th>Questao</th><th>Resposta</th></tr>"
            f"{_ROWS}</table></body></html>")
    assert extract_key(_texto(html)) == {1: "B", 2: "C", 3: "D", 4: "A"}


def test_tabela_de_associacao_no_enunciado_nao_e_gabarito():
    # tabela comum dentro da questao 1, sem contexto de gabarito:
    # nao sobrescreve o inline nem inventa gabarito das outras
    assoc = ("<p>Associe as colunas:</p><table>"
             "<tr><td>1</td><td>A</td></tr><tr><td>2</td><td>B</td></tr>"
             "<tr><td>3</td><td>C</td></tr><tr><td>4</td><td>D</td></tr>"
             "</table>")
    html = f"<html><body>{assoc}{_questoes(inline=True)}</body></html>"
    r = parse_questions(_texto(html))
    assert r["found"] == 4, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 4, r
