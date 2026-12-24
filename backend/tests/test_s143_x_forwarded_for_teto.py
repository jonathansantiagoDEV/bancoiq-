"""S-143 (reauditoria leves): X-Forwarded-For gigante dividido inteiro.

_ip_real/_ip (main.py, lgpd.py, agents.py, mcp_connector.py) faziam
split(",") no header inteiro a cada pedido: cadeia forjada gigante era
varrida e virando lista inteira so para pegar o ultimo item (o IP real
acrescentado pelo proxy). Em main.py/lgpd.py o ultimo item ainda voltava
sem teto e virava chave dos baldes de rate limit/bloqueio de login.

Correcao: fatiar so a cauda de 512 caracteres antes do split (o ultimo
item, acrescentado pelo proxy, fica na cauda) e devolver no maximo 60
caracteres, como agents.py/mcp_connector.py ja faziam. Cadeia legitima
curta nao muda; cadeia forjada longa segue rendendo o ultimo IP real.
"""
import ast
from pathlib import Path
from types import SimpleNamespace

APP = Path(__file__).resolve().parents[1] / "app"
FUNCOES = {
    "main.py": "_ip_real",
    "lgpd.py": "_ip_real",
    "agents.py": "_ip_real",
    "mcp_connector.py": "_ip",
}


def _fonte_e_funcao(arquivo, nome):
    fonte = (APP / arquivo).read_text(encoding="utf-8")
    for no in ast.walk(ast.parse(fonte)):
        if isinstance(no, ast.FunctionDef) and no.name == nome:
            return fonte, ast.get_source_segment(fonte, no)
    raise AssertionError(f"{nome} nao encontrado em {arquivo}")


def _carregar(arquivo, nome):
    _, trecho = _fonte_e_funcao(arquivo, nome)
    espaco = {"Request": object}
    exec(trecho, espaco)
    return espaco[nome]


def _pedido(xff):
    return SimpleNamespace(
        headers={"x-forwarded-for": xff},
        client=SimpleNamespace(host="10.0.0.9"),
    )


def test_cauda_fatiada_antes_do_split_nos_4():
    for arquivo, nome in FUNCOES.items():
        _, trecho = _fonte_e_funcao(arquivo, nome)
        assert "[-512:]" in trecho, (arquivo, trecho)


def test_ultimo_ip_preservado_e_teto_60():
    for arquivo, nome in FUNCOES.items():
        func = _carregar(arquivo, nome)
        # cadeia legitima curta: identico ao comportamento atual
        assert func(_pedido("1.2.3.4, 5.6.7.8")) == "5.6.7.8", arquivo
        # cadeia forjada gigante: ultimo item (proxy) preservado
        gigante = ", ".join(["9.9.9.9"] * 5000) + ", 5.6.7.8"
        assert func(_pedido(gigante)) == "5.6.7.8", arquivo
        # ultimo item gigante: teto de 60, nao vira chave gigante
        assert len(func(_pedido("1.2.3.4, " + "a" * 5000))) == 60, arquivo
        # sem header: IP direto da conexao
        assert func(_pedido("")) == "10.0.0.9", arquivo
