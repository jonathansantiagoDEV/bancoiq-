"""S-476: ano em texto com digito unicode nao-decimal ("²") ou
gigante derrubava carregar_catalogo inteiro.

S-423 normalizou ano texto com isdigit()+int(), mas "²".isdigit()
e True e int("²") levanta ValueError fora do try da carga: um item
malformado do JSON curado derrubava a lista de provas (500).
Ano gigante (milhares de digitos) idem pelo limite do int().
Ano quebrado vale None e o item continua aparecendo (S-423).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s476.db")

from app.services import catalogo  # noqa: E402

_URL = "https://www.concursosfcc.com.br/prova.pdf"


def _prova(pid, ano):
    return {"id": pid, "ano": ano, "url_prova": _URL, "url_gabarito": _URL}


def test_ano_unicode_ou_gigante_nao_derruba_catalogo():
    tmp = Path(tempfile.mkdtemp(prefix="bancoiq-s476-")) / "catalogo.json"
    tmp.write_text(json.dumps({"provas": [
        _prova("unicode", "²"),
        _prova("gigante", "9" * 5000),
        _prova("boa", "2024"),
    ]}), encoding="utf-8")
    original = catalogo.CATALOGO_PATH
    catalogo.CATALOGO_PATH = tmp
    try:
        provas = catalogo.carregar_catalogo()
    finally:
        catalogo.CATALOGO_PATH = original
    por_id = {p["id"]: p["ano"] for p in provas}
    assert por_id == {"unicode": None, "gigante": None, "boa": 2024}, provas


if __name__ == "__main__":
    test_ano_unicode_ou_gigante_nao_derruba_catalogo()
    print("S-476 OK")
