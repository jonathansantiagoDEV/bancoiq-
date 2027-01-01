"""S-868: artigo citado com marcador de numero ("artigo
n.º 37", "artigo nº 37", "art. n. 37", "artigo de numero
37") nao era lido: a citacao sumia e artigo fora do trecho
selecionado escapava do escopo da questao gerada. A forma
pelada ("art. 37") e a romana (S-856) ja eram lidas.
Marcador sem numero depois ("artigo n. civil") segue prosa
sem citacao inventada.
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


def test_artigo_com_marcador_de_numero_vira_citacao():
    for texto in (
            "Conforme o artigo n.º 37 da Constituicao, vale a regra.",
            "Conforme o artigo nº 37 da Constituicao, vale a regra.",
            "Conforme o art. n. 37 da Constituicao, vale a regra.",
            "Conforme o artigo de numero 37 da Constituicao, vale.",
            "Conforme o artigo numero 37 da Constituicao, vale."):
        assert [c["num"] for c in _citacoes(texto)] == [37], texto
    assert [c["num"] for c in _citacoes(
        "artigos n.ºs 37 e 38 da Constituicao")] == [37, 38]
    # controles: marcador sem numero nao inventa citacao e a
    # forma pelada segue igual
    assert _citacoes("O artigo n. civil trata do tema.") == []
    assert [c["num"] for c in _citacoes(
        "art. 37 da Constituicao.")] == [37]


def test_artigo_com_marcador_fora_do_trecho_nao_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O artigo n.º 5 trata da igualdade de todos perante a "
        "lei, conforme o art. 37 da Constituicao Federal.",
        "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37"])
    assert aceitas == [], aceitas


def test_artigo_com_marcador_selecionado_passa():
    trecho = "Art. 37. A administracao publica obedecera aos principios."
    q = _questao(
        "O artigo n.º 37 trata dos principios da administracao "
        "publica brasileira e de seus servidores.",
        "art. 37")
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 37"])
    assert len(aceitas) == 1, aceitas
