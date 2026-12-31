"""S-746: citacao com separador de milhar ("art. 1.034" do CPC,
"art. 1.196" do CC) era lida como art. 1: questao gerada citando
artigo fora do trecho passava no escopo como se fosse o art. 1, e
a legitima do art. 1034 selecionado era rejeitada. Artigo com
ponto de milhar e o mesmo numero sem o ponto; "art. 37." de fim
de frase segue 37."""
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


def test_citacao_com_milhar_le_o_numero_inteiro():
    assert _nums("Conforme o art. 1.034 do CPC.") == [1034]
    assert _nums("artigo 1.196 do Codigo Civil") == [1196]
    assert _nums("arts. 1.034 e 1.035") == [1034, 1035]
    assert _nums("arts. 1.034 a 1.036") == [1034, 1035, 1036]
    assert _citacoes("art. 1.034-A")[0]["suffix"] == "A"
    # controles: ponto de fim de frase e artigo comum intactos
    assert _nums("art. 37. A administracao publica obedecera.") == [37]
    assert _nums("art. 5o, XXIII") == [5]
    assert _citacoes("art. 5o, XXIII")[0]["inciso"] == "XXIII"


def test_fora_do_trecho_com_milhar_nao_passa_como_art_1():
    trecho = "Art. 1. Fundamento um da norma selecionada para o teste."
    q = _questao(
        "O art. 1 define o fundamento e o art. 1.034 trata do "
        "recurso especial cabivel na hipotese.", "art. 1")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho, labels=["art. 1"])
    assert aceitas == [], aceitas


def test_legitima_do_artigo_com_milhar_selecionado_passa():
    trecho = ("Art. 1034. Texto do artigo mil e trinta e quatro "
              "selecionado para o teste de escopo.")
    q = _questao(
        "Conforme o art. 1.034, o recurso especial e cabivel "
        "nas hipoteses previstas no proprio dispositivo.",
        "art. 1.034")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 1034"])
    assert len(aceitas) == 1, aceitas
