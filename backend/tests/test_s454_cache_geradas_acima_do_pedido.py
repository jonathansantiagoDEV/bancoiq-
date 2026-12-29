"""S-454: cache de geradas com mais questoes que o pedido vazava o teto.

S-403 tratou cache fora do formato, mas cache (legado/corrompido)
com 6 questoes validas para um pedido de 5 era servido inteiro:
a validacao usava limite=len(questions) do proprio cache, entao
nada cortava. E o fim repetia pedidas/entregues gravados no cache,
mesmo mentindo (999). Cache acima do pedido vale miss (gera de
novo); pedidas/entregues do fim sao os do pedido/entrega reais.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s454-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")

from app.services import questoes_geradas as qg  # noqa: E402

_LEI = "Art. 5º Todos sao iguais perante a lei, sem distincao."


def _questao(n):
    return {
        "statement": f"Questao numero {n} sobre o art. 5º: todos sao "
                     "iguais perante a lei, sem distincao?",
        "options": {"A": "sim, sem distincao", "B": "nao, ha distincao",
                    "C": "so brasileiros natos", "D": "so maiores",
                    "E": "so servidores"},
        "answer": "A",
        "explanation": "O art. 5º garante igualdade sem distincao.",
        "artigo": "art. 5º",
    }


def _com_cache(monkeypatch, retorno):
    monkeypatch.setattr(qg, "_cache_db_get", lambda chave: retorno)
    monkeypatch.setattr(qg.ai_extract, "available", lambda: False)
    qg._CACHE.clear()


def test_cache_com_mais_que_o_pedido_vira_miss(monkeypatch):
    _com_cache(monkeypatch, {
        "questions": [_questao(n) for n in range(6)],
        "labels": ["art. 5º"], "missing": [], "provider": "cache",
        "pedidas": 5, "entregues": 6, "aviso": ""})
    try:
        eventos = list(qg.generate_stream("CF", _LEI, "5", 5))
    except ValueError as exc:
        assert "indispon" in str(exc), exc
        return
    raise AssertionError(f"cache acima do pedido foi servido: {eventos}")


def test_fim_nao_repete_contagem_mentirosa_do_cache(monkeypatch):
    _com_cache(monkeypatch, {
        "questions": [_questao(1)],
        "labels": ["art. 5º"], "missing": [], "provider": "cache",
        "pedidas": 999, "entregues": 999, "aviso": ""})
    eventos = list(qg.generate_stream("CF", _LEI, "5", 5))
    fim = eventos[-1]
    assert fim["tipo"] == "fim" and fim["cache"], eventos
    assert fim["pedidas"] == 5 and fim["entregues"] == 1, fim
