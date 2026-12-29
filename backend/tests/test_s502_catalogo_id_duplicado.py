"""S-502: id repetido no catalogo curado entregava a mesma prova
duas vezes na lista e a segunda copia ficava inalcancavel
(buscar_prova devolve a primeira): tocar em "Importar" no item
duplicado importava a prova do primeiro, com o rotulo do segundo
na tela. Fica a primeira, padrao do banco Spider (S-478).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s502.db")

from app.services import catalogo  # noqa: E402

_URL = "https://www.concursosfcc.com.br/prova.pdf"


def _prova(pid, cargo):
    return {"id": pid, "banca": "FCC", "orgao": "Orgao", "cargo": cargo,
            "nivel": "medio", "ano": 2024,
            "arquivo_preparado": f"{pid}.json",
            "url_prova": _URL, "url_gabarito": _URL, "disciplinas": []}


def _com_catalogo(fn):
    caminho = Path(tempfile.mkdtemp(prefix="editalize-s502-")) / "cat.json"
    caminho.write_text(json.dumps({"provas": [
        _prova("p1", "Tecnico"),
        _prova("p1", "Analista"),
        _prova("p2", "Tecnico"),
    ]}), encoding="utf-8")
    original = catalogo.CATALOGO_PATH
    catalogo.CATALOGO_PATH = caminho
    try:
        return fn()
    finally:
        catalogo.CATALOGO_PATH = original


def test_id_duplicado_fica_a_primeira():
    provas = _com_catalogo(catalogo.carregar_catalogo)
    assert [(p["id"], p["cargo"]) for p in provas] == [
        ("p1", "Tecnico"), ("p2", "Tecnico")], provas
    assert _com_catalogo(lambda: catalogo.buscar_prova("p1"))["cargo"] \
        == "Tecnico"


if __name__ == "__main__":
    test_id_duplicado_fica_a_primeira()
    print("S-502 OK")
