"""S-388: retomada por Range da lei seca sem conferir o
Content-Range da resposta.

- 206 desalinhado (pediu bytes=4-, servidor devolveu 0-9/10):
  os bytes eram ANEXADOS aos ja guardados e a lei saia duplicada/
  corrompida ("0123" + "0123456789").
- Corpo alem do total declarado era anexado inteiro.
- 416 (Range fora do limite) com os bytes ja completos repetia o
  mesmo pedido 6 vezes e desistia, em vez de aceitar o que tem
  (Content-Range bytes */total).
Retomada alinhada continua igual.
"""
import os
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import lei_seca  # noqa: E402

URL = "https://www.planalto.gov.br/ccivil_03/leis/l9784.htm"
_real_abrir, _real_sleep = lei_seca._abrir_url, lei_seca.time.sleep
lei_seca.time.sleep = lambda s: None


class _Resp:
    def __init__(self, body, status=200, headers=None):
        self._b, self.status = body, status
        self.headers = headers or {}

    def read(self, n=-1):
        b, self._b = self._b[:n], self._b[n:]
        return b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _baixar(respostas):
    pedidos = []

    def fake(req, timeout=20):
        pedidos.append(req.headers.get("Range"))
        r = respostas[len(pedidos) - 1]
        if isinstance(r, Exception):
            raise r
        return r

    lei_seca._abrir_url = fake
    try:
        return lei_seca._baixar_bytes(URL), pedidos
    finally:
        lei_seca._abrir_url = _real_abrir


def test_206_desalinhado_do_inicio_nao_duplica():
    dados, pedidos = _baixar([
        _Resp(b"0123", 200, {"Content-Length": "10"}),
        _Resp(b"0123456789", 206,
              {"Content-Range": "bytes 0-9/10", "Content-Length": "10"}),
    ])
    assert dados == b"0123456789", dados
    assert pedidos == [None, "bytes=4-"], pedidos


def test_206_inicio_errado_recomeca():
    dados, pedidos = _baixar([
        _Resp(b"0123", 200, {"Content-Length": "10"}),
        _Resp(b"6789", 206, {"Content-Range": "bytes 6-9/10"}),
        _Resp(b"0123456789", 200, {"Content-Length": "10"}),
    ])
    assert dados == b"0123456789", dados
    assert pedidos[-1] is None, pedidos  # recomecou sem Range


def test_corpo_alem_do_total_corta():
    dados, _ = _baixar([
        _Resp(b"01234567", 200, {"Content-Length": "10"}),
        _Resp(b"89AB", 206, {"Content-Range": "bytes 8-11/10"}),
    ])
    assert dados == b"0123456789", dados


def test_416_com_bytes_completos_aceita():
    erro = urllib.error.HTTPError(
        URL, 416, "Range Not Satisfiable",
        {"Content-Range": "bytes */10"}, None)
    dados, pedidos = _baixar([
        _Resp(b"0123456789", 200, {"Content-Length": "12"}),
        erro,
    ])
    assert dados == b"0123456789", dados
    assert pedidos == [None, "bytes=10-"], pedidos


def test_retomada_alinhada_igual():
    dados, pedidos = _baixar([
        _Resp(b"0123", 200, {"Content-Length": "10"}),
        _Resp(b"456789", 206, {"Content-Range": "bytes 4-9/10"}),
    ])
    assert dados == b"0123456789", dados
    assert pedidos == [None, "bytes=4-"], pedidos


if __name__ == "__main__":
    test_206_desalinhado_do_inicio_nao_duplica()
    test_206_inicio_errado_recomeca()
    test_corpo_alem_do_total_corta()
    test_416_com_bytes_completos_aceita()
    test_retomada_alinhada_igual()
    lei_seca.time.sleep = _real_sleep
    print("S-388 OK")
