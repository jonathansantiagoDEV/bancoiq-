"""S-125 (leve, reauditoria 2026-12-23): parametros Query sem teto.

stats_assuntos (fonte/nivel) e filtros_prova (12 filtros usados por
/questions, /questions/facetas e /questions/sessao) aceitavam texto
de qualquer tamanho na URL, destoando das rotas irmas ja limitadas
(disciplina 120, topico 160, ano 4, preset 20). Texto gigante ia
para comparacao/SQL/cache sem necessidade. Teto generoso, acima de
qualquer valor real, sem mudar comportamento legitimo.
"""
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import main


def _tetos(func):
    out = {}
    for nome, p in inspect.signature(func).parameters.items():
        meta = getattr(p.default, "metadata", []) or []
        for m in meta:
            if getattr(m, "max_length", None):
                out[nome] = m.max_length
    return out


def test_s125_stats_assuntos_com_teto():
    t = _tetos(main.stats_assuntos)
    assert t.get("fonte") and t["fonte"] <= 40, t
    assert t.get("nivel") and t["nivel"] <= 20, t


def test_s125_filtros_prova_com_teto():
    t = _tetos(main.filtros_prova)
    for nome in ("disciplina", "assunto", "banca", "ano", "orgao",
                 "cargo", "nivel", "fonte", "subject", "topic",
                 "exam_board", "year"):
        assert t.get(nome), (nome, t)
    assert t["ano"] <= 4 and t["year"] <= 4, t
    assert t["disciplina"] >= 60 and t["assunto"] >= 60, t


def test_s125_sessao_modo_com_teto():
    t = _tetos(main.questions_sessao)
    assert t.get("modo") and t["modo"] <= 10, t
