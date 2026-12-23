"""S-022: upload de visitante sem teto enchia disco/banco.

Logado tinha teto de IA na importacao (S-018), mas visitante importava
arquivo de ate 40 MB sem limite nenhum (guardado em disco + texto e
questoes no banco), importava prova do catalogo repetindo o download
oficial, e subia mapa de ate 15 MB gravado no banco sem teto de
quantidade. O id de visitante e trocavel, entao teto por dono nao
segura: a chave e o IP real (_ip_real, ultimo do X-Forwarded-For).
Mapa de logado entra no mesmo teto por conta. Formato invalido e
duplicado nao queimam cota.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s022-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _importar(conteudo, aluno, ip, nome="prova.txt"):
    return client.post(
        f"/imports?aluno={aluno}",
        files={"file": (nome, conteudo, "text/plain")},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"},
    )


def _mapa(conteudo, aluno, ip, nome="mapa.png"):
    return client.post(
        f"/mapas?aluno={aluno}",
        files={"file": (nome, conteudo, "image/png")},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"},
    )


def test_teto_importar_visitante_por_ip_real():
    run = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    assert main._LIMITES_USO["importar_visitante"] == 20
    main._LIMITES_USO["importar_visitante"] = 3
    try:
        # formato invalido nao queima cota
        for _ in range(5):
            r = _importar(b"x", f"visitante-{run}", "9.9.9.1", nome="x.exe")
            assert r.status_code == 415, (r.status_code, r.text)
        # trocar o id de visitante nao zera o balde: chave e o IP real
        for i in range(3):
            r = _importar(f"texto {run} {i}".encode(), f"visitante-{run}-{i}", "9.9.9.1")
            assert r.status_code == 200, (i, r.status_code, r.text)
        r = _importar(f"texto {run} extra".encode(), f"visitante-{run}-extra", "9.9.9.1")
        assert r.status_code == 429, (r.status_code, r.text)
        r = _importar(f"texto {run} outro".encode(), f"visitante-{run}-outro", "8.8.8.1")
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["importar_visitante"] = 20
        main._uso_recente.clear()


def test_teto_mapa_visitante_e_duplicado_nao_queima():
    run = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    assert main._LIMITES_USO["mapa"] == 30
    main._LIMITES_USO["mapa"] = 3
    try:
        for _ in range(5):
            r = _mapa(b"nao-e-imagem-123456", f"visitante-{run}", "9.9.9.2")
            assert r.status_code == 415, (r.status_code, r.text)
        r = _mapa(PNG + run.encode(), f"visitante-{run}", "9.9.9.2")
        assert r.status_code == 200, (r.status_code, r.text)
        for _ in range(5):  # duplicado do mesmo dono nao queima
            r = _mapa(PNG + run.encode(), f"visitante-{run}", "9.9.9.2")
            assert r.status_code == 200, (r.status_code, r.text)
        for i in range(2):
            r = _mapa(PNG + f"{run}-{i}".encode(), f"visitante-{run}-{i}", "9.9.9.2")
            assert r.status_code == 200, (i, r.status_code, r.text)
        r = _mapa(PNG + f"{run}-extra".encode(), f"visitante-{run}-extra", "9.9.9.2")
        assert r.status_code == 429, (r.status_code, r.text)
        r = _mapa(PNG + f"{run}-outro".encode(), f"visitante-{run}-outro", "8.8.8.2")
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["mapa"] = 30
        main._uso_recente.clear()


if __name__ == "__main__":
    test_teto_importar_visitante_por_ip_real()
    test_teto_mapa_visitante_e_duplicado_nao_queima()
    print("test_s022 ok")
