"""S-784: citacao de artigos separados por barra ("arts. 37/38",
"art. 37/38", "arts. 37, 38/39") so conferia o primeiro: o
segundo, fora do trecho selecionado, escapava do escopo da
questao gerada. Lista com virgula/e ja expandia (S-465/S-501);
a barra e a mesma lista. Numero de lei/ano sem artigo nao casa.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.questoes_geradas import _citacoes, _validar  # noqa: E402


def _nums(texto):
    return [c["num"] for c in _citacoes(texto)]


def _questao(explanation, artigo):
    return {
        "statement": "Assinale a alternativa correta sobre o fundamento.",
        "options": {"A": "primeira opcao distinta",
                    "B": "segunda opcao distinta",
                    "C": "terceira opcao distinta",
                    "D": "quarta opcao distinta",
                    "E": "quinta opcao distinta"},
        "answer": "B",
        "explanation": explanation,
        "artigo": artigo,
    }


def test_barra_expande_todos_os_artigos():
    assert _nums("Conforme os arts. 37/38 da Constituicao.") == [37, 38]
    assert _nums("Conforme o art. 37/38 da Constituicao.") == [37, 38]
    assert _nums("arts. 37, 38/39") == [37, 38, 39]
    assert _nums("arts. 37 / 38 e 39") == [37, 38, 39]
    citas = _citacoes("arts. 37/38-A")
    assert [c["num"] for c in citas] == [37, 38]
    assert citas[1]["suffix"] == "A"
    # controles: lista ja conhecida e lei/ano intactos
    assert _nums("arts. 37 e 38") == [37, 38]
    assert _nums("art. 37. A administracao publica obedecera.") == [37]
    assert _nums("Lei n. 8.112/1990") == []


def test_segundo_da_barra_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "Os arts. 37/38 tratam da administracao publica brasileira "
        "e dos servidores publicos em geral.", "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho, labels=["art. 37"])
    assert aceitas == [], aceitas


def test_barra_com_os_dois_selecionados_passa():
    trecho = ("Art. 37. A administracao publica obedecera aos principios.\n"
              "Art. 38. Ao servidor publico da administracao direta.")
    q = _questao(
        "Os arts. 37/38 tratam da administracao publica brasileira "
        "e dos servidores publicos em geral.", "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37", "art. 38"])
    assert len(aceitas) == 1, aceitas
