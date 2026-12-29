"""S-484: Content-Length gigante/unicode derrubava o middleware
limite_corpo com ValueError (500) em vez do 413.

int(declarado) com mais de 4300 digitos estoura o limite de
conversao do Python, e '²'.isdigit() e True mas int('²') falha.
Declarado absurdo vale acima do teto (413) sem converter; nao-ASCII
cai na contagem do fluxo, que segue impondo o teto.
"""
import asyncio
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s484-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main  # noqa: E402


class _Req:
    method = "POST"
    url = SimpleNamespace(path="/auth/entrar")

    def __init__(self, declarado):
        self.headers = {"content-type": "application/json",
                        "content-length": declarado}

    async def stream(self):
        yield b"{}"


async def _next(_request):
    return "passou"


def _chamar(declarado):
    return asyncio.run(main.limite_corpo(_Req(declarado), _next))


def test_content_length_milhares_de_digitos_413():
    resposta = _chamar("9" * 5000)
    assert resposta.status_code == 413, resposta


def test_content_length_digito_unicode_nao_derruba():
    # Nao e numero ASCII: ignora o declarado e conta o fluxo
    # (corpo pequeno passa; o teto do fluxo segue valendo).
    assert _chamar("²") == "passou"


def test_content_length_zeros_a_esquerda_pequeno_passa():
    assert _chamar("0" * 5000 + "2") == "passou"


def test_content_length_normal_acima_do_teto_413():
    resposta = _chamar(str(3 * 1024 * 1024))
    assert resposta.status_code == 413, resposta


if __name__ == "__main__":
    test_content_length_milhares_de_digitos_413()
    test_content_length_digito_unicode_nao_derruba()
    test_content_length_zeros_a_esquerda_pequeno_passa()
    test_content_length_normal_acima_do_teto_413()
    print("S-484 OK")
