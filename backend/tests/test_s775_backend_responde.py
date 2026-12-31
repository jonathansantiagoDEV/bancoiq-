"""S-775: backend nao pode pendurar sem responder.

Incidente 2026-12-31: /health timeout sem bytes por minutos. Agravantes:
health sincrono disputando threadpool, pool_timeout 90s segurando pedidos,
keepalive 24h queimando as 750h gratuitas do Render.
"""
import ast
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parents[1]
MAIN = (RAIZ / "app" / "main.py").read_text(encoding="utf-8")
DATABASE = (RAIZ / "app" / "database.py").read_text(encoding="utf-8")


def test_health_assincrono_sem_threadpool_nem_banco():
    arvore = ast.parse(MAIN)
    health = [n for n in ast.walk(arvore)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and n.name == "health"]
    assert health, "rota /health sumiu"
    assert isinstance(health[0], ast.AsyncFunctionDef), \
        "/health sincrono disputa threadpool com pedidos presos no banco"


def test_pool_falha_rapido_em_vez_de_pendurar_90s():
    m = re.search(r'"pool_timeout":\s*(\d+)', DATABASE)
    assert m, "pool_timeout sumiu"
    assert int(m.group(1)) <= 15, f"pool_timeout {m.group(1)}s pendura pedido"
    m2 = re.search(r'"connect_timeout":\s*(\d+)', DATABASE)
    assert m2 and int(m2.group(1)) <= 5
    assert "statement_timeout" in DATABASE, "query sem teto pode prender conexao"


def test_keepalive_nao_queima_hora_gratuita_na_madrugada():
    assert "_keepalive_ativo" in MAIN, "keepalive sem janela de horario"
    # janela 06:00-23:59 America/Fortaleza (UTC-3): hora UTC 9..2
    arvore = ast.parse(MAIN)
    fn = [n for n in ast.walk(arvore)
          if isinstance(n, ast.FunctionDef) and n.name == "_keepalive_ativo"]
    assert fn, "_keepalive_ativo nao definido"
    codigo = ast.get_source_segment(MAIN, fn[0])
    ns = {}
    exec(codigo, ns)
    ativo = ns["_keepalive_ativo"]
    assert ativo(12) is True    # 09:00 Fortaleza
    assert ativo(2) is True     # 23:00 Fortaleza
    assert ativo(5) is False    # 02:00 Fortaleza (pausa do John)
    assert ativo(8) is False    # 05:00 Fortaleza
    assert ativo(9) is True     # 06:00 Fortaleza
