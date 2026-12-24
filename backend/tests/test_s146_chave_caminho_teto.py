"""S-146 (reauditoria leves): parametros de caminho em texto sem teto.

prova_id (POST /provas/catalogo/{prova_id}/importar) e key nas 7
rotas /lei-seca/{key}... eram str crus: chave gigante era varrida
inteira nas comparacoes do catalogo (find_entry/buscar_prova) e ia
inteira na consulta ao banco (_legal_row), quando a chave real e um
slug curto (ex.: "cf88-b") e o id de prova tambem.

Correcao: alias _ChavePath = Annotated[str, _FPath(max_length=128)]
(padrao _IdPath do S-137) nos 8 parametros. Legitimo nao muda
(404 amigavel segue); gigante recusa 422 antes do handler.

O pacote parcial nao importa o main inteiro; o teste le as
assinaturas via AST e prova a imposicao num mini-app FastAPI com
o mesmo alias.
"""
import ast
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI
from fastapi import Path as _FPath
from fastapi.testclient import TestClient

APP = Path(__file__).resolve().parents[1] / "app"

ROTAS = {
    "importar_prova_catalogo": "prova_id",
    "legal_text": "key",
    "legal_refresh": "key",
    "legal_generate_questions": "key",
    "legal_bank_questions": "key",
    "legal_generate_questions_stream": "key",
    "legal_spider_pedir": "key",
    "legal_set_source": "key",
}


def _funcoes():
    fonte = (APP / "main.py").read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    return fonte, {no.name: no for no in ast.walk(arvore)
                   if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _anotacao(fonte, funcao, parametro):
    for arg in funcao.args.args:
        if arg.arg == parametro:
            return ast.get_source_segment(fonte, arg.annotation) or ""
    raise AssertionError(f"{parametro} nao encontrado em {funcao.name}")


def test_alias_chave_path_com_teto():
    fonte = (APP / "main.py").read_text(encoding="utf-8")
    assert "_ChavePath = Annotated[str, _FPath(max_length=128)]" in fonte


def test_oito_rotas_usam_chave_path():
    fonte, funcoes = _funcoes()
    for nome, parametro in ROTAS.items():
        assert nome in funcoes, nome
        assert _anotacao(fonte, funcoes[nome], parametro) == "_ChavePath", nome


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    _ChavePath = Annotated[str, _FPath(max_length=128)]
    app = FastAPI()

    @app.get("/lei-seca/{key}")
    def legal_text(key: _ChavePath):
        return {"key": key}

    @app.post("/provas/catalogo/{prova_id}/importar")
    def importar(prova_id: _ChavePath):
        return {"prova_id": prova_id}

    cliente = TestClient(app)
    ok = cliente.get("/lei-seca/cf88-b")
    assert ok.status_code == 200 and ok.json() == {"key": "cf88-b"}
    assert cliente.get("/lei-seca/" + "x" * 500).status_code == 422
    ok = cliente.post("/provas/catalogo/fcc-2024/importar")
    assert ok.status_code == 200 and ok.json() == {"prova_id": "fcc-2024"}
    assert cliente.post(
        "/provas/catalogo/" + "x" * 500 + "/importar").status_code == 422
