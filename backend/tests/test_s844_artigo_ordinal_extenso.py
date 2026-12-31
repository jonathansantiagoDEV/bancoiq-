"""S-844: artigo citado por ordinal extenso ("artigo
quinto", "art. quinto", "artigos quinto e sexto",
"artigo decimo terceiro") nao era lido: a citacao sumia e
artigo fora do trecho selecionado escapava do escopo da
questao gerada. Paragrafo/inciso por extenso ja eram lidos
(S-820/S-832), mas a busca do artigo rodava no texto cru,
sem a conversao do ordinal. Ordinal de prosa ("primeiro
dispositivo") segue sem virar citacao.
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


def test_artigo_extenso_vira_numero():
    assert [c["num"] for c in _citacoes(
        "Conforme o artigo quinto da Constituicao, todos sao "
        "iguais perante a lei.")] == [5]
    assert [c["num"] for c in _citacoes(
        "Conforme o art. quinto, todos sao iguais.")] == [5]
    assert [c["num"] for c in _citacoes(
        "O artigo decimo terceiro trata do tema.")] == [13]
    assert [c["num"] for c in _citacoes(
        "artigos quinto e sexto da Constituicao")] == [5, 6]
    # controles: ordinal de prosa nao inventa citacao e a
    # forma numerica segue igual
    assert _citacoes("O primeiro dispositivo trata da igualdade.") == []
    assert [c["num"] for c in _citacoes(
        "art. 5o, inciso I, da Constituicao.")] == [5]
    assert [c["num"] for c in _citacoes(
        "art. 103-A da Constituicao.")] == [103]


def test_artigo_extenso_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O artigo quinto trata da igualdade de todos perante "
        "a lei, conforme o art. 37 da Constituicao Federal.",
        "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37"])
    assert aceitas == [], aceitas


def test_artigo_extenso_selecionado_passa():
    trecho = "Art. 5. Todos sao iguais perante a lei."
    q = _questao(
        "O artigo quinto trata da igualdade de todos perante "
        "a lei brasileira e dos direitos fundamentais.",
        "art. 5")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 5"])
    assert len(aceitas) == 1, aceitas
