"""S-423: item do catalogo com ano em texto ("2024", edicao manual
do JSON curado) ou sem ano derrubava GET /provas/catalogo inteiro
(sorted de int+str / KeyError em p["ano"]), em vez de normalizar
como o resto do catalogo malformado (S-207/S-208)."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-s423-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s423.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/up"
os.environ.pop("ADMIN_EMAILS", None)

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.services import catalogo  # noqa: E402

_URL = "https://www.concursosfcc.com.br/prova.pdf"


def _prova(pid, ano_marcador):
    p = {"id": pid, "banca": "FCC", "orgao": "Orgao", "cargo": "Cargo",
         "nivel": "medio", "arquivo_preparado": f"{pid}.json",
         "url_prova": _URL, "url_gabarito": _URL, "disciplinas": []}
    if ano_marcador != "ausente":
        p["ano"] = ano_marcador
    return p


def _com_catalogo(fn):
    caminho = Path(_tmp) / "catalogo-s423.json"
    caminho.write_text(json.dumps({"provas": [
        _prova("p2023", 2023),
        _prova("p2024", "2024"),
        _prova("psemano", "ausente"),
        _prova("panoquebrado", "vinte"),
    ]}), encoding="utf-8")
    original = catalogo.CATALOGO_PATH
    catalogo.CATALOGO_PATH = caminho
    try:
        return fn()
    finally:
        catalogo.CATALOGO_PATH = original


def test_ano_normalizado_na_carga():
    provas = _com_catalogo(catalogo.carregar_catalogo)
    anos = {p["id"]: p.get("ano") for p in provas}
    assert anos == {"p2023": 2023, "p2024": 2024,
                    "psemano": None, "panoquebrado": None}, anos
    # filtro por ano continua casando o item que veio em texto
    filtradas = _com_catalogo(
        lambda: catalogo.filtrar(catalogo.carregar_catalogo(), ano="2024"))
    assert [p["id"] for p in filtradas] == ["p2024"], filtradas


def test_rota_catalogo_nao_quebra():
    def _rota():
        with SessionLocal() as db:
            return main_mod.provas_catalogo(
                request=None, q="", nivel="", ano="",
                aluno="user:999423", db=db)
    out = _com_catalogo(_rota)
    assert out["total"] == 4, out
    assert out["anos"] == [2024, 2023], out["anos"]


if __name__ == "__main__":
    test_ano_normalizado_na_carga()
    test_rota_catalogo_nao_quebra()
    print("S-423 OK")
