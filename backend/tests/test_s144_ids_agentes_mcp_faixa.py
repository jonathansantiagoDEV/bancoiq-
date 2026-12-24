"""S-144 (reauditoria leves): ids de caminho fora do main.py sem faixa.

O S-137 protegeu os ids de caminho do main.py, mas agents.py
(task_id nas 5 rotas de tarefa) e mcp_connector.py (chave_id ao
revogar) seguiam com int puro: inteiro acima do bigint ia direto a
query (db.get/filter_by) e estourava no Postgres (500) em vez do
404 amigavel. Na listagem de tarefas, since gigante tinha o mesmo
destino (AgentTask.id > since) e status gigante era comparado
inteiro na query.

Correcao: alias _IdPath Annotated[int, Path(ge=1, le=bigint)] nos
dois routers (padrao do main.py), since com Query(ge=0, le=bigint)
e status com Query(max_length=32) -- valores reais sao curtos
(pending/claimed/done/failed/blocked). Legitimo nao muda; gigante
recusa 422 antes do handler.

O pacote parcial nao importa os routers inteiros; o teste le as
assinaturas via AST e prova a imposicao num mini-app FastAPI com as
mesmas declaracoes.
"""
import ast
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Path as FPath, Query
from fastapi.testclient import TestClient

APP = Path(__file__).resolve().parents[1] / "app"
BIGINT = 9223372036854775807


def _assinaturas(arquivo):
    fonte = (APP / arquivo).read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    achadas = {}
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            achadas[no.name] = (fonte, no)
    return fonte, achadas


def _arg(fonte, func, nome):
    args = func.args.args
    defaults = [None] * (len(args) - len(func.args.defaults)) + list(func.args.defaults)
    for arg, default in zip(args, defaults):
        if arg.arg == nome:
            anotacao = ast.get_source_segment(fonte, arg.annotation) if arg.annotation else ""
            padrao = ast.get_source_segment(fonte, default) if default else ""
            return anotacao or "", padrao or ""
    raise AssertionError(f"{nome} nao encontrado em {func.name}")


def test_task_id_com_faixa_nas_5_rotas():
    fonte, funcs = _assinaturas("agents.py")
    assert "_IdPath = Annotated[int, Path(ge=1, le=9223372036854775807)]" in fonte
    for nome in ("detalhe", "claim", "heartbeat", "responder", "auditar"):
        anotacao, _ = _arg(fonte, funcs[nome][1], "task_id")
        assert anotacao == "_IdPath", (nome, anotacao)


def test_chave_id_mcp_com_faixa():
    fonte, funcs = _assinaturas("mcp_connector.py")
    assert "_IdPath = Annotated[int, Path(ge=1, le=9223372036854775807)]" in fonte
    anotacao, _ = _arg(fonte, funcs["revogar_chave"][1], "chave_id")
    assert anotacao == "_IdPath", anotacao


def test_listar_status_e_since_com_teto():
    fonte, funcs = _assinaturas("agents.py")
    anotacao_status, _ = _arg(fonte, funcs["listar"][1], "status")
    anotacao_since, _ = _arg(fonte, funcs["listar"][1], "since")
    assert "Query(max_length=32)" in anotacao_status, anotacao_status
    assert "Query(ge=0, le=9223372036854775807)" in anotacao_since, anotacao_since


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    app = FastAPI()
    IdPath = Annotated[int, FPath(ge=1, le=BIGINT)]

    @app.get("/tasks/{task_id}")
    def detalhe(task_id: IdPath):
        return {"id": task_id}

    @app.get("/tasks")
    def listar(status: Annotated[str, Query(max_length=32)] = "pending",
               since: Annotated[int, Query(ge=0, le=BIGINT)] = 0):
        return {"status": status, "since": since}

    cliente = TestClient(app)
    assert cliente.get("/tasks/25").status_code == 200
    assert cliente.get(f"/tasks/{BIGINT + 1}").status_code == 422
    assert cliente.get("/tasks/0").status_code == 422
    ok = cliente.get("/tasks", params={"status": "pending", "since": 25})
    assert ok.status_code == 200 and ok.json() == {"status": "pending", "since": 25}
    assert cliente.get("/tasks", params={"since": BIGINT + 1}).status_code == 422
    assert cliente.get("/tasks", params={"since": -1}).status_code == 422
    assert cliente.get("/tasks", params={"status": "x" * 100}).status_code == 422
