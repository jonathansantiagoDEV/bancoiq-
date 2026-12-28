"""S-409: banco Spider, excluir com item nao-hashavel derrubava a
rota (TypeError) e selecao 'art. 0' rotulava art. 0o em vez de
recusar trecho invalido."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.banco_spider import buscar

def test_excluir_sujo_nao_derruba():
    r = buscar("cf88", "art. 5", 5, [["x"], {"a": 1}, None, 123])
    assert r["entregues"] >= 1, r

def test_artigo_zero_recusado():
    try:
        buscar("cf88", "art. 0", 5)
    except ValueError:
        return
    raise AssertionError("art. 0 aceito")

if __name__ == "__main__":
    test_excluir_sujo_nao_derruba(); test_artigo_zero_recusado()
    print("S-409 OK")
