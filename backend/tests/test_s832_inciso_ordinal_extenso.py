"""S-832: inciso citado por ordinal extenso ("inciso
primeiro", "incisos primeiro e segundo do art. 5", "inciso
vigesimo terceiro") nao era lido: a citacao virava o artigo
pelado e inciso fora do trecho selecionado escapava do
escopo da questao gerada. Paragrafo por extenso ja era lido
(S-820); inciso so em romano. Ordinal de prosa ("primeiro
dispositivo") segue sem virar inciso.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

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


def test_inciso_extenso_vira_romano():
    assert [c["inciso"] for c in _citacoes(
        "Conforme o art. 5, inciso primeiro, da Constituicao."
    )] == ["I"]
    assert [c["inciso"] for c in _citacoes(
        "art. 5, inciso vigesimo terceiro")] == ["XXIII"]
    assert [c["inciso"] for c in _citacoes(
        "O inciso segundo do art. 5 trata da igualdade."
    )] == ["II"]
    assert [c["inciso"] for c in _citacoes(
        "incisos primeiro e segundo do art. 5")] == ["I", "II"]
    assert [c["inciso"] for c in _citacoes(
        "art. 5, incisos primeiro, segundo e terceiro"
    )] == ["I", "II", "III"]
    # controles: ordinal de prosa nao inventa inciso
    assert [c["inciso"] for c in _citacoes(
        "art. 5, primeiro dispositivo sobre a igualdade."
    )] == [None]
    assert [c["inciso"] for c in _citacoes(
        "art. 5, inciso I, da Constituicao.")] == ["I"]


def test_inciso_extenso_fora_do_trecho_nao_passa():
    trecho = "Art. 5. Todos sao iguais perante a lei."
    q = _questao(
        "O art. 5, inciso primeiro, trata da igualdade de todos "
        "perante a lei brasileira e dos direitos fundamentais.",
        "art. 5, II")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 5, II"])
    assert aceitas == [], aceitas


def test_inciso_extenso_selecionado_passa():
    trecho = "Art. 5. Todos sao iguais perante a lei."
    q = _questao(
        "O art. 5, inciso primeiro, trata da igualdade de todos "
        "perante a lei brasileira e dos direitos fundamentais.",
        "art. 5, I")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 5, I"])
    assert len(aceitas) == 1, aceitas
