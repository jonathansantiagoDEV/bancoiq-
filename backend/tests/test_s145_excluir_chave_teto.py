"""S-145 (reauditoria leves): modelos LGPD/MCP sem teto.

ExcluirContaIn (lgpd.py): confirmacao gigante era stripada inteira
antes de comparar com "EXCLUIR" e email gigante era normalizado
inteiro antes de comparar com o da conta. NovaChaveIn
(mcp_connector.py): nome gigante era stripado inteiro antes da
truncagem em 80 do handler.

Correcao: tetos generosos no schema -- confirmacao 32 (real:
"EXCLUIR"), email 320 (mesmo teto dos schemas de auth, S-132),
nome 1000 (handler trunca em 80). senha fica sem teto aqui, como
nos schemas de auth: conferir_senha ja recusa >SENHA_MAX.
Legitimo nao muda; gigante recusa 422 antes do handler.

O pacote parcial nao importa os routers inteiros; o teste le as
declaracoes via AST e prova a imposicao num mini-app FastAPI com
os mesmos modelos.
"""
import ast
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

APP = Path(__file__).resolve().parents[1] / "app"


def _classe(arquivo, nome):
    fonte = (APP / arquivo).read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.ClassDef) and no.name == nome:
            return fonte, no
    raise AssertionError(f"{nome} nao encontrado em {arquivo}")


def _campo(fonte, classe, nome):
    for no in classe.body:
        if isinstance(no, ast.AnnAssign) and getattr(no.target, "id", "") == nome:
            return ast.get_source_segment(fonte, no.value) if no.value else ""
    raise AssertionError(f"{nome} nao encontrado em {classe.name}")


def test_excluir_conta_com_teto():
    fonte, classe = _classe("lgpd.py", "ExcluirContaIn")
    assert "max_length=32" in _campo(fonte, classe, "confirmacao")
    assert "max_length=320" in _campo(fonte, classe, "email")


def test_nova_chave_nome_com_teto():
    fonte, classe = _classe("mcp_connector.py", "NovaChaveIn")
    assert "max_length=1000" in _campo(fonte, classe, "nome")


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    class ExcluirContaIn(BaseModel):
        confirmacao: str = Field(default="", max_length=32)
        senha: str = ""
        email: str = Field(default="", max_length=320)

    class NovaChaveIn(BaseModel):
        nome: str = Field(default="Minha IA", max_length=1000)

    app = FastAPI()

    @app.post("/excluir")
    def excluir(data: ExcluirContaIn):
        return {"ok": data.confirmacao.strip() == "EXCLUIR"}

    @app.post("/chaves")
    def chaves(data: NovaChaveIn):
        return {"nome": (data.nome or "Minha IA").strip()[:80]}

    cliente = TestClient(app)
    ok = cliente.post("/excluir", json={"confirmacao": "EXCLUIR",
                                        "email": "a@b.com"})
    assert ok.status_code == 200 and ok.json() == {"ok": True}
    assert cliente.post("/excluir",
                        json={"confirmacao": "x" * 5000}).status_code == 422
    assert cliente.post("/excluir",
                        json={"confirmacao": "EXCLUIR",
                              "email": "x" * 5000}).status_code == 422
    ok = cliente.post("/chaves", json={"nome": "Claude do John"})
    assert ok.status_code == 200 and ok.json() == {"nome": "Claude do John"}
    assert cliente.post("/chaves",
                        json={"nome": "x" * 5000}).status_code == 422
