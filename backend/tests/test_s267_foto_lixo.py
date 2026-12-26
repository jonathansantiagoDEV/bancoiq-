"""S-267: foto de perfil aceitava lixo com prefixo de imagem.

PUT /auth/preferencias so conferia prefixo data:image + tamanho:
base64 invalido, texto e ate outro formato com prefixo trocado eram
gravados e devolvidos no perfil. Regra: decodificar com validate=True
e conferir a assinatura contra o tipo declarado (mapas.detectar_tipo,
>=12 bytes). PNG real salva; vazia remove; None nao mexe; >400k segue
recusando.
"""
import base64
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s267-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
r = client.post("/auth/registrar", json={
    "email": f"s267-{uuid.uuid4().hex[:8]}@exemplo.com", "senha": "senha-forte-123",
    "nome": "S267"})
assert r.status_code in (200, 201), r.text
H = {"Authorization": f"Bearer {r.json()['token']}"}

# PNG 1x1 real
PNG_1X1 = ("data:image/png;base64,"
           "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
           "Xw8AAwMCAO+ip1sAAAAASUVORK5CYII=")
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 20


def _put(foto):
    return client.put("/auth/preferencias", headers=H,
                      json={"foto": foto})


def test_base64_invalido_recusa_400():
    assert _put("data:image/png;base64,lixo!!!").status_code == 400


def test_texto_com_prefixo_png_recusa_400():
    lixo = base64.b64encode(b"isto nao e imagem nenhuma").decode()
    assert _put(f"data:image/png;base64,{lixo}").status_code == 400


def test_jpeg_com_prefixo_png_recusa_400():
    jpeg = base64.b64encode(JPEG_BYTES).decode()
    assert _put(f"data:image/png;base64,{jpeg}").status_code == 400
    # o mesmo conteudo com o prefixo certo passa
    r = _put(f"data:image/jpeg;base64,{jpeg}")
    assert r.status_code == 200, r.text


def test_png_real_salva_e_vazia_remove():
    r = _put(PNG_1X1)
    assert r.status_code == 200, r.text
    assert r.json()["foto"] == PNG_1X1
    # None nao mexe
    r = client.put("/auth/preferencias", headers=H, json={})
    assert r.status_code == 200 and r.json()["foto"] == PNG_1X1
    # vazia remove, como hoje
    r = _put("")
    assert r.status_code == 200 and r.json()["foto"] == ""


def test_maior_que_400k_segue_400():
    grande = "data:image/png;base64," + "A" * 400_001
    assert _put(grande).status_code == 400


if __name__ == "__main__":
    test_base64_invalido_recusa_400()
    test_texto_com_prefixo_png_recusa_400()
    test_jpeg_com_prefixo_png_recusa_400()
    test_png_real_salva_e_vazia_remove()
    test_maior_que_400k_segue_400()
    print("S-267 OK")
