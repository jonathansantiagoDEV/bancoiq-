"""S-820: paragrafo citado por ordinal extenso ("paragrafo
primeiro", "§ segundo", "paragrafos primeiro e segundo do
art. 37") nao era lido: a citacao virava o artigo pelado e
paragrafo fora do trecho selecionado escapava do escopo da
questao gerada. So "paragrafo unico" e o numero eram lidos.
Ordinal de prosa ("primeiro dispositivo", "segundo o art.")
segue sem virar paragrafo.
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


def test_ordinal_extenso_vira_paragrafo():
    assert [c["paragrafo"] for c in _citacoes(
        "Conforme o art. 37, paragrafo primeiro, da Constituicao."
    )] == ["1"]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, § segundo")] == ["2"]
    assert [c["paragrafo"] for c in _citacoes(
        "O paragrafo terceiro do art. 37 trata dos servidores."
    )] == ["3"]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, paragrafos primeiro e segundo")] == ["1", "2"]
    assert [c["paragrafo"] for c in _citacoes(
        "paragrafos primeiro, segundo e terceiro do art. 37"
    )] == ["1", "2", "3"]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, paragrafo decimo primeiro")] == ["11"]
    # controles: ordinal de prosa nao inventa paragrafo
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, primeiro dispositivo sobre a administracao."
    )] == [None]
    assert [c["paragrafo"] for c in _citacoes(
        "Segundo o art. 37, a administracao obedecera aos principios."
    )] == [None]
    assert [c["paragrafo"] for c in _citacoes(
        "art. 37, paragrafo unico")] == ["unico"]


def test_paragrafo_extenso_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O art. 37, paragrafo primeiro, trata da administracao "
        "publica brasileira e dos servidores publicos em geral.",
        "art. 37, § 2")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37, § 2º"])
    assert aceitas == [], aceitas


def test_paragrafo_extenso_selecionado_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O art. 37, paragrafo primeiro, trata da administracao "
        "publica brasileira e dos servidores publicos em geral.",
        "art. 37, § 1")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37, § 1º"])
    assert len(aceitas) == 1, aceitas
