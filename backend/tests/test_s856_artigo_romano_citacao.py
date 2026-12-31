"""S-856: artigo citado em algarismo romano ("artigo
XXXVII", "art. XXXVII", "artigos XXXVII e XXXVIII", forma
da DUDH "Artigo XXX") nao era lido: a citacao sumia e
artigo fora do trecho selecionado escapava do escopo da
questao gerada. Numero e ordinal extenso (S-844) ja eram
lidos. Romano de inciso ("art. 5, XXIII") segue inciso, e
palavra de prosa apos "artigo" nao vira citacao.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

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


def test_artigo_romano_vira_numero():
    assert [c["num"] for c in _citacoes(
        "Conforme o artigo XXXVII da Constituicao, vale a regra "
        "da administracao publica.")] == [37]
    assert [c["num"] for c in _citacoes(
        "Conforme o art. XXXVII, vale a regra.")] == [37]
    assert [c["num"] for c in _citacoes(
        "O Artigo XXX da Declaracao garante o direito.")] == [30]
    assert [c["num"] for c in _citacoes(
        "artigos XXXVII e XXXVIII da Constituicao")] == [37, 38]
    assert [c["num"] for c in _citacoes(
        "artigos XXXVII a XXXIX da Constituicao")] == [37, 38, 39]
    # controles: romano apos virgula e inciso, nao artigo novo;
    # prosa apos "artigo" nao inventa citacao
    citas = _citacoes("art. 5, XXIII, da Constituicao.")
    assert [c["num"] for c in citas] == [5], citas
    assert citas[0]["inciso"] == "XXIII", citas
    assert _citacoes("O artigo civil trata do tema.") == []
    assert [c["num"] for c in _citacoes(
        "art. 103-A da Constituicao.")] == [103]


def test_artigo_romano_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O artigo V trata da igualdade de todos perante a lei, "
        "conforme o art. 37 da Constituicao Federal.",
        "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37"])
    assert aceitas == [], aceitas


def test_artigo_romano_selecionado_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O artigo XXXVII trata dos principios da administracao "
        "publica brasileira e de seus servidores.",
        "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37"])
    assert len(aceitas) == 1, aceitas
