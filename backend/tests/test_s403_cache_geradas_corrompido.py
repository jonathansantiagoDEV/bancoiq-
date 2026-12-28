"""S-403: cache persistente de questoes geradas com JSON fora do
formato (lista, legado/corrompido) derrubava generate_stream com
AttributeError ('list' object has no attribute 'get') = 500 na
rota, em vez de descartar o cache e gerar de novo. Cache e
regeneravel: formato errado vale miss, nunca erro."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import questoes_geradas as qg

_LEI = "Art. 5º Todos sao iguais perante a lei, sem distincao."


def _com_cache(monkeypatch, retorno):
    monkeypatch.setattr(qg, "_cache_db_get", lambda chave: retorno)
    monkeypatch.setattr(qg.ai_extract, "available", lambda: False)
    qg._CACHE.clear()


def test_cache_lista_vira_miss_nao_500(monkeypatch):
    _com_cache(monkeypatch, ["lixo"])
    try:
        list(qg.generate_stream("CF", _LEI, "5", 5))
        raise AssertionError("devia cair no caminho sem IA")
    except ValueError as exc:
        assert "indispon" in str(exc), exc


def test_cache_questions_nao_lista_vira_miss(monkeypatch):
    _com_cache(monkeypatch, {"questions": "abcde"})
    try:
        list(qg.generate_stream("CF", _LEI, "5", 5))
        raise AssertionError("devia cair no caminho sem IA")
    except ValueError as exc:
        assert "indispon" in str(exc), exc


def test_cache_valido_segue_servindo(monkeypatch):
    questao = {
        "statement": "Segundo o art. 5º, todos sao iguais perante "
                     "a lei, sem distincao de qualquer natureza?",
        "options": {"A": "sim, sem distincao", "B": "nao, ha distincao",
                    "C": "so brasileiros natos", "D": "so maiores",
                    "E": "so servidores"},
        "answer": "A",
        "explanation": "O art. 5º garante igualdade sem distincao.",
        "artigo": "art. 5º",
    }
    _com_cache(monkeypatch, {"questions": [questao], "labels": ["art. 5º"],
                             "missing": [], "provider": "cache",
                             "pedidas": 5, "entregues": 1, "aviso": ""})
    eventos = list(qg.generate_stream("CF", _LEI, "5", 5))
    assert eventos[-1]["tipo"] == "fim" and eventos[-1]["cache"], eventos
    assert eventos[0]["question"]["answer"] in "ABCDE", eventos
