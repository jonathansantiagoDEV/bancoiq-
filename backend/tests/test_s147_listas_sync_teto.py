"""S-147 (reauditoria leves): listas/dicionario de sync sem teto.

_DestaquesSyncIn.itens/removidos (main.py) e EstadoIn.itens
(schemas.py) nao tinham max_length: lista/dicionario gigante era
parseado inteiro (cada destaque com textos de ate ~240 mil
caracteres) antes da recusa amigavel do handler (413 acima de
2000 destaques; 400 acima de 80 chaves de estado).

Correcao no padrao do S-130: teto de 10x o limite do handler
(itens/removidos 20000, estado 800), preservando a recusa
amigavel na faixa intermediaria; gigante recusa 422 no schema.

O pacote parcial nao importa o main inteiro; o teste le as
declaracoes via AST, importa o schemas (importavel) e prova a
imposicao num mini-app FastAPI com os mesmos tetos.
"""
import ast
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

APP = Path(__file__).resolve().parents[1] / "app"


def _campo(arquivo, classe, nome):
    fonte = (APP / arquivo).read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.ClassDef) and no.name == classe:
            for item in no.body:
                if isinstance(item, ast.AnnAssign) and getattr(
                        item.target, "id", "") == nome:
                    return ast.get_source_segment(fonte, item) or ""
    raise AssertionError(f"{classe}.{nome} nao encontrado em {arquivo}")


def test_destaques_sync_com_teto():
    itens = _campo("main.py", "_DestaquesSyncIn", "itens")
    removidos = _campo("main.py", "_DestaquesSyncIn", "removidos")
    assert "max_length=20000" in itens, itens
    assert "max_length=20000" in removidos, removidos


def test_estado_in_com_teto():
    itens = _campo("schemas.py", "EstadoIn", "itens")
    assert "max_length=800" in itens, itens


def test_mini_app_recusa_gigante_e_aceita_legitimo():
    class DestaqueIn(BaseModel):
        client_id: str = Field(max_length=500)

    class DestaquesSyncIn(BaseModel):
        itens: list[DestaqueIn] = Field(default=[], max_length=20000)
        removidos: list[str] = Field(default=[], max_length=20000)

    class EstadoItemIn(BaseModel):
        valor: object = None
        atualizadoEm: int = 0

    class EstadoIn(BaseModel):
        itens: dict[str, EstadoItemIn] = Field(default={}, max_length=800)

    app = FastAPI()

    @app.put("/destaques/sincronizar")
    def sincronizar(data: DestaquesSyncIn):
        return {"itens": len(data.itens), "removidos": len(data.removidos)}

    @app.put("/estado")
    def estado(data: EstadoIn):
        return {"itens": len(data.itens)}

    cliente = TestClient(app)
    ok = cliente.put("/destaques/sincronizar", json={
        "itens": [{"client_id": "a"}], "removidos": ["b"]})
    assert ok.status_code == 200 and ok.json() == {"itens": 1, "removidos": 1}
    gigante = cliente.put("/destaques/sincronizar", json={
        "itens": [{"client_id": "a"}] * 20001, "removidos": []})
    assert gigante.status_code == 422
    gigante = cliente.put("/destaques/sincronizar", json={
        "itens": [], "removidos": ["b"] * 20001})
    assert gigante.status_code == 422
    ok = cliente.put("/estado", json={"itens": {"bancoiq_x": {"valor": 1}}})
    assert ok.status_code == 200 and ok.json() == {"itens": 1}
    gigante = cliente.put("/estado", json={
        "itens": {f"bancoiq_{i}": {"valor": 1} for i in range(801)}})
    assert gigante.status_code == 422
