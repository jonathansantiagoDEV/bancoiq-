"""S-045: Hoje, cockpit e estatisticas sem teto.

GET /hoje, GET /cockpit/topicos e GET /cockpit/topico montam a fila do
dia e o score de todos os topicos (agregacoes sobre questoes,
tentativas, revisoes e leis do dono, sem LIMIT) e GET /stats carrega
todas as tentativas do dono (join com a questao, sem LIMIT) corrigindo
a disciplina de cada uma em Python. Nenhum tinha teto: repetir em loop
prendia CPU/banda e o visitante trocando o id do aparelho (?aluno=)
escapava de cota por dono.

Uso real conferido no front: /hoje e /cockpit/topicos so na abertura
da tela (sem polling), /cockpit/topico a cada topico aberto e /stats
com polling de 20 s na tela de painel/desempenho (cache de 15 s no
front, ~180/h legitimo) mais recargas forcadas. Tetos generosos p/
esse uso: tela_hoje 300/h, cockpit_topicos 300/h, cockpit_topico
600/h e estatisticas 1200/h (logado pela conta, visitante pelo IP
real).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s045-")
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
            r = client.get(url.format(aluno="aparelho-s045"), headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # terceira chamada do mesmo IP: 429, id trocado nao zera
        r = client.get(url.format(aluno="outro-aparelho-s045"), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = client.get(url.format(aluno="aparelho-s045"),
                       headers={"x-forwarded-for": f"1.2.3.4, {outro}"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def test_teto_tela_hoje_visitante_por_ip():
    _confere_teto("tela_hoje", 300, "/hoje?aluno={aluno}", "9.9.9.50")


def test_teto_cockpit_topicos_visitante_por_ip():
    _confere_teto("cockpit_topicos", 300, "/cockpit/topicos?aluno={aluno}",
                  "9.9.9.52")


def test_teto_cockpit_topico_visitante_por_ip():
    # topico inexistente ainda passa pela montagem (404 depois da busca);
    # o teto cobra antes, entao usa um topico que o servico resolve ou
    # aceita 404 nas duas primeiras e 429 na terceira.
    assert main._LIMITES_USO["cockpit_topico"] == 600
    main._LIMITES_USO["cockpit_topico"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.54"}
        url = ("/cockpit/topico?disciplina=Direito%20Constitucional"
               "&topico=Inexistente&aluno={aluno}")
        for _ in range(2):
            r = client.get(url.format(aluno="aparelho-s045"), headers=cab)
            assert r.status_code in (200, 404), (r.status_code, r.text)
        r = client.get(url.format(aluno="outro-aparelho-s045"), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        r = client.get(url.format(aluno="aparelho-s045"),
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.55"})
        assert r.status_code in (200, 404), (r.status_code, r.text)
    finally:
        main._LIMITES_USO["cockpit_topico"] = 600


def test_teto_estatisticas_visitante_por_ip():
    _confere_teto("estatisticas", 1200, "/stats?aluno={aluno}", "9.9.9.56")
