"""S-141 (reauditoria leves): header Authorization sem teto no main.py.

Os 6 pontos que recebem Authorization (_exigir_login, aluno_id,
usuario_atual, sair, import_file e a sessao de questoes) aceitavam
header gigante: o token inteiro era varrido (strip/lower/startswith)
e hasheado em SHA-256 a cada pedido em usuario_do_token, mesmo o
token real de sessao tendo poucas dezenas de caracteres. Teto
generoso de 512 no Header recusa o gigante com 422 antes do handler,
sem tocar token legitimo nem o 401 de token invalido comum.

O pacote parcial nao importa app.main inteiro; o teste le as
assinaturas via AST e prova a imposicao num mini-app FastAPI com o
mesmo teto declarado. Restam fora deste pacote (fila): x_agent_key
em agents.py, authorization em lgpd.py/mcp_connector.py.
"""
import ast
from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def _tetos_authorization():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    achados = []
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = no.args.args
        defaults = [None] * (len(args) - len(no.args.defaults)) + list(no.args.defaults)
        for arg, default in zip(args, defaults):
            if arg.arg != "authorization":
                continue
            if not (isinstance(default, ast.Call)
                    and getattr(default.func, "id", "") == "Header"):
                continue  # _token_do_header: argumento comum, nao header
            teto = None
            if True:
                for kw in default.keywords:
                    if kw.arg == "max_length":
                        teto = ast.literal_eval(kw.value)
            achados.append((no.name, teto))
    return achados


def test_todos_authorization_com_teto():
    achados = _tetos_authorization()
    assert len(achados) == 6, achados
    assert all(teto == 512 for _, teto in achados), achados


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    app = FastAPI()

    @app.get("/protegido")
    def protegido(authorization: str = Header("", max_length=512)):
        return {"tamanho": len(authorization)}

    cliente = TestClient(app)
    ok = cliente.get("/protegido",
                     headers={"Authorization": "Bearer " + "a" * 43})
    assert ok.status_code == 200
    gigante = cliente.get("/protegido",
                          headers={"Authorization": "Bearer " + "a" * 600})
    assert gigante.status_code == 422
