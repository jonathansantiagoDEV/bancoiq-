"""S-047: disciplinas, destaques, mapas e imports sem teto.

GET /disciplinas varre subject+enunciado do acervo inteiro do dono
para contar por disciplina efetiva, GET /destaques devolve ate 5000
itens do dono, GET /mapas lista os metadados de todos os mapas do dono sem LIMIT
(os bytes sao deferred, nao carregam na listagem) e
GET /imports faz 3 contagens agrupadas + lista de arquivos. Nenhum
tinha teto: repetir em loop prendia CPU/banda/RAM e o visitante
trocando o id do aparelho (?aluno=) escapava de cota por dono.

Uso real: /disciplinas na abertura da tela, /destaques 1x por carga
da pagina, /mapas ao abrir o acervo/checar visitante e /imports com
cache de 30 s no front. Tetos generosos p/ esse uso:
disciplinas_lista 600/h, destaques_lista 600/h, mapas_lista 300/h e
imports_lista 600/h (logado pela conta, visitante pelo IP real).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s047-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _confere_teto(recurso, teto, url, ip):
    assert main._LIMITES_USO[recurso] == teto
    main._LIMITES_USO[recurso] = 2
    try:
        cab = {"x-forwarded-for": f"1.2.3.4, {ip}"}
        for _ in range(2):
            r = client.get(url.format(aluno="aparelho-s047"), headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # terceira chamada do mesmo IP: 429, id trocado nao zera
        r = client.get(url.format(aluno="outro-aparelho-s047"), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = client.get(url.format(aluno="aparelho-s047"),
                       headers={"x-forwarded-for": f"1.2.3.4, {outro}"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def test_teto_disciplinas_visitante_por_ip():
    _confere_teto("disciplinas_lista", 600, "/disciplinas?aluno={aluno}",
                  "9.9.9.72")


def test_teto_destaques_visitante_por_ip():
    _confere_teto("destaques_lista", 600, "/destaques?aluno={aluno}",
                  "9.9.9.74")


def test_teto_mapas_visitante_por_ip():
    _confere_teto("mapas_lista", 300, "/mapas?aluno={aluno}",
                  "9.9.9.76")


def test_teto_imports_visitante_por_ip():
    _confere_teto("imports_lista", 600, "/imports?aluno={aluno}",
                  "9.9.9.78")
