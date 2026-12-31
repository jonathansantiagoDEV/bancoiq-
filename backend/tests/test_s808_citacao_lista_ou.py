"""S-808: lista de citacoes com "ou" ("arts. 37 ou 38",
"incisos I ou II", "§§ 1 ou 2", "alineas a ou b") so conferia
a primeira parte: a segunda, fora do trecho selecionado,
escapava do escopo da questao gerada. Lista com virgula/e/barra
ja expandia (S-465/S-784/S-796); "ou" e a mesma lista.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.questoes_geradas import _citacoes, _validar  # noqa: E402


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


def test_ou_expande_artigos_e_partes():
    assert [c["num"] for c in _citacoes(
        "Conforme os arts. 37 ou 38 da Constituicao.")] == [37, 38]
    assert [c["num"] for c in _citacoes(
        "arts. 37, 38 ou 39")] == [37, 38, 39]
    assert [c["inciso"] for c in _citacoes(
        "art. 5, incisos I ou II") if c["inciso"]] == ["I", "II"]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, §§ 1 ou 2")] == ["1", "2"]
    assert [c["alinea"] for c in _citacoes(
        "art. 5, alineas a ou b") if c["alinea"]] == ["a", "b"]
    # controles: "ou" de prosa nao inventa citacao
    assert [c["num"] for c in _citacoes(
        "art. 37 ou outro dispositivo da Constituicao.")] == [37]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, § 1 ou 2 meses de prazo.")] == ["1"]


def test_segundo_do_ou_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "Os arts. 37 ou 38 tratam da administracao publica brasileira "
        "e dos servidores publicos em geral.", "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho, labels=["art. 37"])
    assert aceitas == [], aceitas


def test_ou_com_os_dois_selecionados_passa():
    trecho = ("Art. 37. A administracao publica obedecera aos principios.\n"
              "Art. 38. Ao servidor publico da administracao direta.")
    q = _questao(
        "Os arts. 37 ou 38 tratam da administracao publica brasileira "
        "e dos servidores publicos em geral.", "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37", "art. 38"])
    assert len(aceitas) == 1, aceitas
