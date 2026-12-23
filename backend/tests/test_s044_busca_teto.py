"""S-044: busca global e indice sem teto.

GET /busca varre o acervo inteiro do dono + base (sem LIMIT no SQL,
sem_acento em cada enunciado) a cada termo, e GET /busca/indice monta
o indice completo (questoes, destaques, mapas, paragrafos de todas as
leis) quando o cache de 3 min vence ou o dono muda. Nenhum dos dois
tinha teto: repetir em loop prendia CPU/banda e o visitante trocando
o id do aparelho (?aluno=) escapava de cota por dono.

Uso real conferido no front (Cockpit.tsx do head d202342): o indice e
pre-carregado UMA vez (900 ms apos montar, cache de modulo) e a
digitacao filtra local; /busca so e fallback enquanto o indice nao
chegou (debounce 60 ms, cache por termo, minimo 2 letras). Tetos
generosos p/ esse uso: busca_global 600/h, busca_indice 60/h (logado
pela conta, visitante pelo IP real). Termo com menos de 2 letras nao
varre nada (retorno vazio no servico) e nao queima cota.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s044-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_teto_busca_global_visitante_por_ip():
    assert main._LIMITES_USO["busca_global"] == 600
    main._LIMITES_USO["busca_global"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.44"}
        # termo curto nao varre nem queima cota
        for _ in range(3):
            r = client.get("/busca?q=a&aluno=aparelho-s044", headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        for _ in range(2):
            r = client.get("/busca?q=defensoria&aluno=aparelho-s044",
                           headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # terceira busca de verdade do mesmo IP: 429, id trocado nao zera
        r = client.get("/busca?q=defensoria&aluno=outro-aparelho-s044",
                       headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        r = client.get("/busca?q=defensoria&aluno=aparelho-s044",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.45"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["busca_global"] = 600


def test_teto_busca_indice_visitante_por_ip():
    assert main._LIMITES_USO["busca_indice"] == 60
    main._LIMITES_USO["busca_indice"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.46"}
        for _ in range(2):
            r = client.get("/busca/indice?aluno=aparelho-s044", headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        r = client.get("/busca/indice?aluno=outro-aparelho-s044",
                       headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        r = client.get("/busca/indice?aluno=aparelho-s044",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.47"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["busca_indice"] = 60
