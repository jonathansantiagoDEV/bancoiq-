"""S-046: revisao, assuntos, facetas e sessao sem teto.

GET /revisao/hoje monta a fila de revisao do dono, GET /stats/assuntos
agrega tentativas por disciplina/assunto, GET /questions/facetas faz 9
contagens agrupadas por chamada (cache de 60 s por dono/filtros) e
GET /questions/sessao varre id/enunciado/disciplina do acervo inteiro
do dono + base para dedupe antes de fatiar (tamanho ate 5000). Nenhum
tinha teto: repetir em loop prendia CPU/banda e o visitante trocando
o id do aparelho (?aluno=) escapava de cota por dono (nas facetas,
ainda forcava cache miss a cada id novo).

Uso real: /revisao/hoje a cada troca de tela (cache de 30 s no
front), /stats/assuntos na tela de desempenho, /questions/facetas a
cada filtro (cache de 60 s no backend: acerto de cache nao queima
cota, so a contagem de verdade) e /questions/sessao ao montar sessao.
Tetos generosos p/ esse uso: revisao_hoje 600/h, stats_assuntos
300/h, questoes_facetas 1200/h e questoes_sessao 300/h (logado pela
conta, visitante pelo IP real). Filtro/modo invalido (400) nao
queima cota.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s046-")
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
            r = client.get(url.format(aluno="aparelho-s046"), headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # terceira chamada do mesmo IP: 429, id trocado nao zera
        r = client.get(url.format(aluno="outro-aparelho-s046"), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = client.get(url.format(aluno="aparelho-s046"),
                       headers={"x-forwarded-for": f"1.2.3.4, {outro}"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def test_teto_revisao_hoje_visitante_por_ip():
    _confere_teto("revisao_hoje", 600, "/revisao/hoje?aluno={aluno}",
                  "9.9.9.60")


def test_teto_stats_assuntos_visitante_por_ip():
    _confere_teto("stats_assuntos", 300, "/stats/assuntos?aluno={aluno}",
                  "9.9.9.62")
    # fonte invalida (400) nao queima cota
    main._LIMITES_USO["stats_assuntos"] = 1
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.64"}
        r = client.get("/stats/assuntos?fonte=x&aluno=aparelho-s046",
                       headers=cab)
        assert r.status_code == 400, (r.status_code, r.text)
        r = client.get("/stats/assuntos?aluno=aparelho-s046", headers=cab)
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["stats_assuntos"] = 300


def test_teto_questoes_facetas_visitante_por_ip():
    # cada chamada usa aluno/filtro que forca contagem de verdade
    # (cache miss); acerto de cache nao queima cota.
    assert main._LIMITES_USO["questoes_facetas"] == 1200
    main._LIMITES_USO["questoes_facetas"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.66"}
        for ano in ("2024", "2025"):
            r = client.get(f"/questions/facetas?ano={ano}&aluno=aparelho-s046",
                           headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # mesma chamada de novo: cache, sem queimar cota nem 429
        r = client.get("/questions/facetas?ano=2025&aluno=aparelho-s046",
                       headers=cab)
        assert r.status_code == 200, (r.status_code, r.text)
        # contagem nova do mesmo IP com id trocado: 429
        r = client.get("/questions/facetas?ano=2026&aluno=outro-aparelho-s046",
                       headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        r = client.get("/questions/facetas?ano=2026&aluno=outro-aparelho-s046",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.67"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["questoes_facetas"] = 1200


def test_teto_questoes_sessao_visitante_por_ip():
    _confere_teto("questoes_sessao", 300,
                  "/questions/sessao?tamanho=5&aluno={aluno}", "9.9.9.68")
    # modo invalido (400) nao queima cota
    main._LIMITES_USO["questoes_sessao"] = 1
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.70"}
        r = client.get("/questions/sessao?modo=x&aluno=aparelho-s046",
                       headers=cab)
        assert r.status_code == 400, (r.status_code, r.text)
        r = client.get("/questions/sessao?tamanho=5&aluno=aparelho-s046",
                       headers=cab)
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["questoes_sessao"] = 300
