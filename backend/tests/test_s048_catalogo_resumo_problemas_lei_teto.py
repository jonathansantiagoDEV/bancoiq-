"""S-048: catalogo de provas, resumo de tentativas, problemas e lei seca sem teto.

GET /provas/catalogo relê o JSON do catalogo do disco (2x por chamada)
e faz 2 contagens agrupadas sobre o acervo inteiro do dono;
GET /attempts/resumo carrega TODAS as tentativas do dono sem LIMIT
para montar respondidas/erros; GET /acervo/problemas devolve todas
as questoes em revisao com enunciado/alternativas/comentario, sem
LIMIT; GET /lei-seca carrega as linhas de LegalText inteiras
(content incluido, nao e deferred) so para listar o catalogo e
GET /lei-seca/{key} sanitiza e devolve o texto integral da norma a
cada chamada. Nenhum tinha teto: repetir em loop prendia
CPU/banda/RAM e o visitante trocando o id do aparelho (?aluno=)
escapava de cota por dono. Lei seca nao recebe aluno (rota publica
compartilhada), entao a cota dela e pelo IP real para todo mundo.

Uso real: catalogo com debounce de 300 ms ao filtrar, resumo com
cache de 15 s no front, problemas 1x ao abrir a Curadoria, lei seca
ao abrir a tela/abrir uma norma (com 1 nova tentativa automatica).
Tetos generosos p/ esse uso: provas_catalogo 600/h,
tentativas_resumo 1200/h, acervo_problemas 300/h,
lei_seca_catalogo 600/h e lei_seca_texto 600/h (logado pela conta
onde ha aluno, visitante pelo IP real; lei seca sempre pelo IP).
"""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s048-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LegalText  # noqa: E402

client = TestClient(app)
_cab_cache = {}
def _cab_principal():
    if "h" not in _cab_cache:
        r = client.post("/auth/registrar", json={"email": "principal@s048.test", "senha": "senha-forte-123", "nome": "Principal"})
        _cab_cache["h"] = {"Authorization": f"Bearer {r.json()['token']}"}
    return _cab_cache["h"]


def _confere_teto(recurso, teto, url, ip):
    assert main._LIMITES_USO[recurso] == teto
    main._LIMITES_USO[recurso] = 2
    try:
        cab = {"x-forwarded-for": f"1.2.3.4, {ip}", **(_cab_principal() if "lei-seca" in url else {})}
        for _ in range(2):
            r = client.get(url.format(aluno="aparelho-s048"), headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # terceira chamada do mesmo IP: 429, id trocado nao zera
        r = client.get(url.format(aluno="outro-aparelho-s048"), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = client.get(url.format(aluno="aparelho-s048"),
                       headers={"x-forwarded-for": f"1.2.3.4, {outro}", **(_cab_principal() if "lei-seca" in url else {})})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def test_teto_provas_catalogo_visitante_por_ip():
    _confere_teto("provas_catalogo", 600,
                  "/provas/catalogo?aluno={aluno}", "9.9.9.80")


def test_teto_attempts_resumo_visitante_por_ip():
    _confere_teto("tentativas_resumo", 1200,
                  "/attempts/resumo?aluno={aluno}", "9.9.9.82")


def test_teto_acervo_problemas_visitante_por_ip():
    _confere_teto("acervo_problemas", 300,
                  "/acervo/problemas?aluno={aluno}", "9.9.9.84")


def test_teto_lei_seca_catalogo_por_ip():
    _confere_teto("lei_seca_catalogo", 600, "/lei-seca", "9.9.9.86")


def test_teto_lei_seca_texto_por_ip():
    # copia guardada completa e recente: GET nao baixa da fonte oficial
    db = SessionLocal()
    db.query(LegalText).filter_by(owner_id=main.OWNER, key="lai").delete()
    db.add(LegalText(
        owner_id=main.OWNER, key="lai",
        url="https://www.planalto.gov.br/x",
        content=("Art. 1 Texto guardado da lei de acesso a informacao.\n"
                 "Art. 47 Texto final guardado, copia completa."),
        fetched_at=datetime.utcnow(), last_error=""))
    db.commit()
    db.close()
    _confere_teto("lei_seca_texto", 600, "/lei-seca/lai", "9.9.9.88")
    # norma inexistente: 404 sem queimar cota (cota so apos achar a norma)
    main._LIMITES_USO["lei_seca_texto"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.90", **_cab_principal()}
        for _ in range(3):
            r = client.get("/lei-seca/norma-que-nao-existe", headers=cab)
            assert r.status_code == 404, (r.status_code, r.text)
        r = client.get("/lei-seca/lai", headers=cab)
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["lei_seca_texto"] = 600
