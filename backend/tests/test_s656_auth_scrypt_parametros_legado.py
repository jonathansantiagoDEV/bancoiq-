"""S-656: password_hash legado/corrompido com parametros
scrypt absurdos (p=1000, r gigante) passava cru para o
hashlib.scrypt: conferir_senha gastava ~1 minuto de CPU por
tentativa de login daquela conta (medido p=1000 -> 56s), sem
teto nenhum -- o n gigante o OpenSSL recusa, o p/r nao.
S-101 pos teto no tamanho da senha; os parametros gravados
ficaram sem conferencia.

Parametro fora de faixa sa (n potencia de 2, r/p pequenos,
salt/dk de tamanho normal, trabalho total limitado) recusa
sem chamar o scrypt; hash legitimo atual (16384/8/1) segue
conferindo igual. Nao muda credencial nenhuma: so robustez
de dado legado.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s656-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.services import auth  # noqa: E402


def test_hash_legitimo_continua_conferindo():
    guardado = auth.hash_senha("senha-normal-656")
    assert auth.conferir_senha("senha-normal-656", guardado) is True
    assert auth.conferir_senha("outra-senha-656", guardado) is False


def test_parametros_absurdos_nao_chegam_ao_scrypt():
    chamadas = []
    original = auth.hashlib.scrypt

    def espião(*args, **kwargs):
        chamadas.append(kwargs)
        return b"\x00" * kwargs.get("dklen", 32)

    auth.hashlib.scrypt = espião
    try:
        for guardado in (
                f"scrypt$16384$8$1000${'00' * 16}${'00' * 32}",
                f"scrypt$16384$100000$1${'00' * 16}${'00' * 32}",
                f"scrypt$3$8$1${'00' * 16}${'00' * 32}",
                f"scrypt$16384$8$1${'00' * 5000}${'00' * 32}",
                f"scrypt$16384$8$1${'00' * 16}${'00' * 5000}",
                f"scrypt$-16384$8$1${'00' * 16}${'00' * 32}"):
            assert auth.conferir_senha("senha-qualquer",
                                       guardado) is False, guardado
    finally:
        auth.hashlib.scrypt = original
    assert chamadas == [], chamadas


if __name__ == "__main__":
    test_hash_legitimo_continua_conferindo()
    test_parametros_absurdos_nao_chegam_ao_scrypt()
    print("S-656 OK")
