"""S-060: teto de corpo nao-multipart (JSON/form) por rota.

Uploads multipart ja tinham teto em fluxo (15/40 MB), mas corpo
JSON era parseado inteiro na RAM sem limite: POST /auth/entrar ou
/leitura/ler com centenas de MB prendia a memoria do processo
(Render gratuito, 512 MB), varios sem login.

Correcao: middleware com teto por rota antes do parse (padrao
2 MB; /estado e /destaques/sincronizar 40 MB pelo teto legitimo
ja existente; PUT /lei-seca/{key} 16 MB p/ texto oficial),
conferindo Content-Length e tambem o fluxo sem ele (chunked).
Multipart fica fora: o teto dele e o _receber_upload em fluxo.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s060-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)

MB = 1024 * 1024


def test_json_gigante_sem_login_413():
    corpo = b'{"email":"a@b.com","senha":"' + b"x" * (3 * MB) + b'"}'
    r = client.post("/auth/entrar", content=corpo,
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413, (r.status_code, r.text[:200])


def test_json_normal_passa_do_teto():
    # Corpo pequeno chega na rota (401 de credencial, nao 413).
    r = client.post("/auth/entrar",
                    json={"email": "a@b.com", "senha": "errada123"})
    assert r.status_code == 401, (r.status_code, r.text[:200])


def test_chunked_sem_content_length_413():
    def pedacos():
        yield b'{"email":"a@b.com","senha":"'
        for _ in range(3):
            yield b"x" * MB
        yield b'"}'

    r = client.post("/auth/entrar", content=pedacos(),
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413, (r.status_code, r.text[:200])


def test_estado_teto_maior_nao_barra_3mb():
    # /estado legitimo pode passar de 2 MB (80 itens x 400 mil):
    # 3 MB chega na rota (401 sem login), nao morre no teto.
    corpo = b'{"itens":{"bancoiq_x":{"valor":"' + b"x" * (3 * MB) + b'"}}}'
    r = client.put("/estado", content=corpo,
                   headers={"Content-Type": "application/json"})
    assert r.status_code != 413, (r.status_code, r.text[:200])


def test_multipart_fora_do_teto_json():
    # Multipart tem teto proprio em fluxo; 3 MB de campo de texto
    # no /edital/mapear chega na rota (401 sem login), nao 413 daqui.
    r = client.post("/edital/mapear",
                    files={"texto": (None, "x" * (3 * MB))})
    assert r.status_code != 413, (r.status_code, r.text[:200])


if __name__ == "__main__":
    test_json_gigante_sem_login_413()
    test_json_normal_passa_do_teto()
    test_chunked_sem_content_length_413()
    test_estado_teto_maior_nao_barra_3mb()
    test_multipart_fora_do_teto_json()
    print("S-060 ok")
