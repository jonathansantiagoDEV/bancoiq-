"""S-142 (fila do S-141): headers de credencial sem teto fora do main.py.

x_agent_key (8 rotas de agents.py), authorization de lgpd.py e de
mcp_connector.py aceitavam header gigante: a chave inteira era
varrida e hasheada (em agents.py, uma vez por chave ativa no loop de
_auth) a cada pedido, com chave/token reais de poucas dezenas de
caracteres. No MCP, _auth_chave le o header direto do request e o
segredo do regex nao tinha teto antes do hash. Teto generoso de 512
recusa o gigante antes do handler (422) ou com o mesmo 401 de chave
invalida (_auth_chave), sem tocar credencial legitima.

O pacote parcial nao importa os routers inteiros; o teste le as
assinaturas via AST e prova a imposicao num mini-app FastAPI com o
mesmo teto declarado.
"""
import ast
from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

APP = Path(__file__).resolve().parents[1] / "app"


def _tetos(arquivo, nome_arg):
    arvore = ast.parse((APP / arquivo).read_text(encoding="utf-8"))
    achados = []
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = no.args.args
        defaults = [None] * (len(args) - len(no.args.defaults)) + list(no.args.defaults)
        for arg, default in zip(args, defaults):
            if arg.arg != nome_arg:
                continue
            if not (isinstance(default, ast.Call)
                    and getattr(default.func, "id", "") == "Header"):
                continue
            teto = None
            for kw in default.keywords:
                if kw.arg == "max_length":
                    teto = ast.literal_eval(kw.value)
            achados.append((no.name, teto))
    return achados


def test_x_agent_key_com_teto_nas_8_rotas():
    achados = _tetos("agents.py", "x_agent_key")
    assert len(achados) == 8, achados
    assert all(teto == 512 for _, teto in achados), achados


def test_authorization_lgpd_e_mcp_com_teto():
    for arquivo in ("lgpd.py", "mcp_connector.py"):
        achados = _tetos(arquivo, "authorization")
        assert len(achados) == 1, (arquivo, achados)
        assert achados[0][1] == 512, (arquivo, achados)


def test_auth_chave_mcp_recusa_gigante_antes_do_hash():
    fonte = (APP / "mcp_connector.py").read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.FunctionDef) and no.name == "_auth_chave":
            corpo = ast.get_source_segment(fonte, no)
            assert "len(bruto) > 512" in corpo, corpo
            return
    raise AssertionError("_auth_chave nao encontrado")


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    app = FastAPI()

    @app.get("/agente")
    def agente(x_agent_key: str | None = Header(default=None, max_length=512)):
        return {"tamanho": len(x_agent_key or "")}

    cliente = TestClient(app)
    ok = cliente.get("/agente", headers={"X-Agent-Key": "a" * 43})
    assert ok.status_code == 200
    gigante = cliente.get("/agente", headers={"X-Agent-Key": "a" * 600})
    assert gigante.status_code == 422
