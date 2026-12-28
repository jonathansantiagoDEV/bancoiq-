"""S-397: MCP, limite float inteiro (10.0) era recusado.

_limite_int aceitava float integral na guarda, mas convertia com
int(str(valor)): str(10.0)="10.0" e str(1e30)="1e+30" estouravam
ValueError e a ferramenta devolvia erro amigavel em vez do limite
(clampado no teto). Cliente MCP que serializa numero como 10.0
(JSON nao distingue int/float em varias linguagens) nao conseguia
buscar questoes/erros nem ler lei com limite.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s397.db")

from app.mcp_connector import _limite_int  # noqa: E402


def test_float_inteiro_vale_como_inteiro():
    assert _limite_int(10.0, 10, 1, 30) == 10
    assert _limite_int(1.0, 10, 1, 30) == 1
    assert _limite_int(12000.0, 12000, 500, 30000) == 12000


def test_float_inteiro_clampa_no_teto_e_no_piso():
    assert _limite_int(1e30, 10, 1, 30) == 30
    assert _limite_int(-5.0, 10, 1, 30) == 1
    assert _limite_int(0.0, 10, 1, 30) == 1


def test_float_fracionario_e_lixo_continuam_erro():
    for valor in (10.5, float("inf"), float("nan"), True, [10], "dez"):
        try:
            _limite_int(valor, 10, 1, 30)
        except ValueError:
            continue
        raise AssertionError(f"{valor!r} devia ser recusado")


def test_inteiro_e_texto_numerico_seguem():
    assert _limite_int(7, 10, 1, 30) == 7
    assert _limite_int("7", 10, 1, 30) == 7
    assert _limite_int(None, 10, 1, 30) == 10
    assert _limite_int("", 10, 1, 30) == 10


if __name__ == "__main__":
    test_float_inteiro_vale_como_inteiro()
    test_float_inteiro_clampa_no_teto_e_no_piso()
    test_float_fracionario_e_lixo_continuam_erro()
    test_inteiro_e_texto_numerico_seguem()
    print("S-397 OK")
