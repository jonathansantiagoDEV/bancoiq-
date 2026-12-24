"""S-140 (reauditoria leves): campos Form sem teto.

edital_mapear.texto, import_file banca/ano/orgao/cargo/nivel/fonte e
enviar_mapa titulo/disciplina aceitavam texto gigante: o handler/servico
trunca ou normaliza depois (banca 80, orgao/cargo 160, titulo 160,
disciplina 120; mapear le 180 mil com aviso S-122), mas o gigante era
varrido inteiro (strip/concat/normalizacao) a cada pedido, destoando
dos Query/schemas ja com teto (S-125/S-131..S-139). Tetos generosos
acima das truncagens; texto do edital 1 milhao preserva o aviso de
corte em 180 mil para colagens longas legitimas.

O pacote parcial nao importa app.main inteiro; o teste le as
assinaturas via AST e prova a imposicao num mini-app FastAPI com os
mesmos tetos declarados.
"""
import ast
from pathlib import Path

from fastapi import FastAPI, Form
from fastapi.testclient import TestClient

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
ESPERADO = {
    "edital_mapear": {"texto": 1_000_000},
    "import_file": {"banca": 500, "ano": 32, "orgao": 1000,
                    "cargo": 1000, "nivel": 100, "fonte": 100},
    "enviar_mapa": {"titulo": 1000, "disciplina": 500},
}


def _tetos_form():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    achados = {}
    for no in arvore.body:
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if no.name not in ESPERADO:
            continue
        args = no.args.args
        defaults = [None] * (len(args) - len(no.args.defaults)) + list(no.args.defaults)
        tetos = {}
        for arg, default in zip(args, defaults):
            if (isinstance(default, ast.Call)
                    and getattr(default.func, "id", "") == "Form"):
                for kw in default.keywords:
                    if kw.arg == "max_length":
                        tetos[arg.arg] = ast.literal_eval(kw.value)
        achados[no.name] = tetos
    return achados


def test_tetos_declarados():
    assert _tetos_form() == ESPERADO


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    app = FastAPI()

    @app.post("/importar")
    def importar(banca: str = Form("", max_length=500),
                 ano: str = Form("", max_length=32),
                 titulo: str = Form("", max_length=1000)):
        return {"banca": banca, "ano": ano, "titulo": titulo}

    cliente = TestClient(app)
    ok = cliente.post("/importar", data={"banca": "FCC", "ano": "2026",
                                         "titulo": "Mapa de Constitucional"})
    assert ok.status_code == 200
    gigante = cliente.post("/importar", data={"banca": "x" * 501})
    assert gigante.status_code == 422
    gigante_ano = cliente.post("/importar", data={"ano": "9" * 33})
    assert gigante_ano.status_code == 422
