"""S-152 (reauditoria leves): senha de entrada sem teto no schema.

SENHA_MAX real e 1024 (services/auth.py): registrar recusa >1024 com
mensagem amigavel e conferir_senha/redefinir recusam >1024 antes do
scrypt. Mas os campos senha/nova_senha/senha_atual aceitavam texto de
megabytes, parseado/copiado inteiro antes dessa recusa. Teto generoso
de 10240 (10x) nos schemas: o intermediario (1025..10240) preserva a
recusa amigavel/False de hoje; o absurdo recusa 422 antes do handler.
Legitimo nao muda.
"""
import ast
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

APP = Path(__file__).resolve().parents[1] / "app"
_spec = importlib.util.spec_from_file_location(
    "schemas_s152", APP / "schemas.py")
schemas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schemas)

ABSURDA = "x" * 20_000
INTERMEDIARIA = "x" * 2_000  # > SENHA_MAX 1024, <= teto: handler recusa


class _Recusa:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        assert exc_type is not None and issubclass(exc_type, ValidationError), \
            "esperava ValidationError"
        return True


def _campo(arquivo, classe_nome, campo):
    fonte = (APP / arquivo).read_text(encoding="utf-8")
    for no in ast.walk(ast.parse(fonte)):
        if isinstance(no, ast.ClassDef) and no.name == classe_nome:
            for item in no.body:
                if isinstance(item, ast.AnnAssign) and \
                        getattr(item.target, "id", "") == campo:
                    return ast.get_source_segment(fonte, item.value) or ""
    raise AssertionError(f"{classe_nome}.{campo} nao encontrado em {arquivo}")


def test_schemas_auth_senha_absurda_recusa():
    with _Recusa():
        schemas.RegistrarIn(email="a@b.com", senha=ABSURDA)
    with _Recusa():
        schemas.EntrarIn(email="a@b.com", senha=ABSURDA)
    with _Recusa():
        schemas.RedefinirSenhaIn(token="t" * 64, nova_senha=ABSURDA)
    # intermediario segue p/ a recusa amigavel/False do handler
    assert schemas.RegistrarIn(senha=INTERMEDIARIA).senha == INTERMEDIARIA
    assert schemas.EntrarIn(senha=INTERMEDIARIA).senha == INTERMEDIARIA
    assert schemas.RedefinirSenhaIn(
        nova_senha=INTERMEDIARIA).nova_senha == INTERMEDIARIA
    assert schemas.EntrarIn(senha="senha-legitima").senha == "senha-legitima"


def test_senha_atual_e_excluir_conta_com_teto():
    assert "max_length=10240" in _campo(
        "main.py", "_SupabaseGoogleIn", "senha_atual")
    assert "max_length=10240" in _campo("lgpd.py", "ExcluirContaIn", "senha")


def test_mini_app_422_gigante_200_legitimo():
    app = FastAPI()

    @app.post("/entrar")
    def _entrar(data: schemas.EntrarIn):
        return {"ok": bool(data.senha)}

    client = TestClient(app, raise_server_exceptions=False)
    assert client.post(
        "/entrar", json={"senha": ABSURDA}).status_code == 422
    assert client.post(
        "/entrar", json={"senha": INTERMEDIARIA}).status_code == 200
    assert client.post(
        "/entrar", json={"senha": "senha-legitima"}).status_code == 200
