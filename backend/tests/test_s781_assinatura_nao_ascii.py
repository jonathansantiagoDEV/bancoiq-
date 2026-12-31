import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import hashlib, hmac
from app.config import settings
from app.services import comercial

def test_assinatura_nao_ascii_recusa_sem_500():
    # signature vem da query string, controlada por quem chama:
    # compare_digest(str, str) levanta TypeError com nao-ASCII, e o
    # webhook respondia 500 em vez de 401 p/ assinatura invalida.
    antigo = settings.kiwify_webhook_token
    settings.kiwify_webhook_token = "token-teste"
    try:
        corpo = b"{}"
        valida = hmac.new(b"token-teste", corpo, hashlib.sha1).hexdigest()
        assert comercial.assinatura_valida(corpo, valida) is True
        assert comercial.assinatura_valida(corpo, valida.upper()) is True
        assert comercial.assinatura_valida(corpo, "é" * 40) is False
        assert comercial.assinatura_valida(corpo, "assinatura-ç") is False
        assert comercial.assinatura_valida(corpo, "0" * 40) is False
        assert comercial.assinatura_valida(corpo, "") is False
        # Tipo errado tambem recusa, sem excecao.
        assert comercial.assinatura_valida(corpo, valida.encode()) is False
        assert comercial.assinatura_valida(corpo, [valida]) is False
    finally:
        settings.kiwify_webhook_token = antigo
