"""S-132: tetos de entrada nos campos de auth sem teto no schema.

email_valido ja recusa >254 e o token de reset real tem 64
caracteres (token_urlsafe(48)), nome e truncado em 80 no handler e
termos_versao do cadastro e ignorado (grava a do servidor); sem
teto, texto gigante era normalizado/hasheado/consultado inteiro.
Senha fica fora: handler ja tem teto proprio com mensagem amigavel.
Tetos generosos: email 320, nome 1000, termos_versao 32, token 256.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import EntrarIn, RecuperarSenhaIn, RedefinirSenhaIn, RegistrarIn


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_gigantes_recusados():
    assert _recusado(lambda: RegistrarIn(email="x" * 321))
    assert _recusado(lambda: RegistrarIn(nome="x" * 1001))
    assert _recusado(lambda: RegistrarIn(termos_versao="x" * 33))
    assert _recusado(lambda: EntrarIn(email="x" * 321))
    assert _recusado(lambda: RecuperarSenhaIn(email="x" * 321))
    assert _recusado(lambda: RedefinirSenhaIn(token="x" * 257))


def test_legitimo_passa():
    assert RegistrarIn(email="voce@exemplo.com", nome="John",
                       termos_versao="2026-12-21").nome == "John"
    assert RegistrarIn().email == ""
    assert EntrarIn(email="voce@exemplo.com").email == "voce@exemplo.com"
    assert RecuperarSenhaIn(email="voce@exemplo.com").email == "voce@exemplo.com"
    assert RedefinirSenhaIn(token="x" * 64).token == "x" * 64
