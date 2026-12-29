"""S-486: surrogate solto (JSON "\\ud800") no payload de /agents
passava no _payload e derrubava a criacao/resposta com 500 no
commit (banco recusa o encode UTF-8 do titulo/corpo).

Payload com texto que nao e UTF-8 valido recusa 422 na leitura,
antes de gravar; texto legitimo (acento/emoji) segue igual.
"""
import asyncio
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s486-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402
from app import agents  # noqa: E402


class _Req:
    headers = {}

    def __init__(self, corpo: bytes):
        self._corpo = corpo

    async def body(self):
        return self._corpo

    async def json(self):
        return json.loads(self._corpo)


def _payload(corpo: bytes):
    return asyncio.run(agents._payload(_Req(corpo)))


def test_payload_surrogate_422():
    for corpo in (b'{"title": "\\ud800"}',
                  b'{"body": ["ok", {"x": "\\udfff"}]}',
                  b'{"\\ud800": 1}'):
        try:
            _payload(corpo)
        except HTTPException as exc:
            assert exc.status_code == 422, exc.status_code
        else:
            raise AssertionError(f"surrogate nao pode passar: {corpo!r}")


def test_payload_legitimo_segue_passando():
    dados = _payload('{"title": "correção 🎓"}'.encode())
    assert dados == {"title": "correção 🎓"}, dados


if __name__ == "__main__":
    test_payload_surrogate_422()
    test_payload_legitimo_segue_passando()
    print("S-486 OK")
