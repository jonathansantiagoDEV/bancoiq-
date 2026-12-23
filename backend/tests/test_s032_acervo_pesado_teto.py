"""S-032: operacoes pesadas de acervo sem teto.

POST /acervo/saneamento varre o acervo inteiro do dono (questoes +
texto extraido de todos os arquivos-fonte) a cada chamada, mesmo na
simulacao (aplicar=false), e POST /acervo/classificacao varre a base
compartilhada inteira. Nenhum dos dois tinha limite: repetir em loop
prendia CPU do servidor (visitante troca de id, entao o teto dele e
por IP real; logado/admin, pela conta). Correcao: recurso
acervo_pesado em _LIMITES_USO, cobrado antes de varrer; quem nao e
admin na classificacao (403) nao queima cota.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s032-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
_chamadas = {"sanear": 0}


def _sanear_falso(db, owner, aplicar):
    _chamadas["sanear"] += 1
    return {"ok": True, "owner": owner, "aplicar": aplicar}


main.saneamento.sanear = _sanear_falso


def test_teto_de_saneamento_visitante_por_ip():
    run = uuid.uuid4().hex[:8]
    aluno = f"s032{run}"
    assert main._LIMITES_USO["acervo_pesado"] == 10
    main._LIMITES_USO["acervo_pesado"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.41"}
        for _ in range(2):
            r = client.post(f"/acervo/saneamento?aluno={aluno}",
                            headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        assert _chamadas["sanear"] == 2
        # terceira varredura estoura o teto e nem comeca
        r = client.post(f"/acervo/saneamento?aluno={aluno}", headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        assert _chamadas["sanear"] == 2
        # trocar o id de visitante nao zera a cota (mesmo IP)
        r = client.post(f"/acervo/saneamento?aluno={aluno}x", headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria
        r = client.post(f"/acervo/saneamento?aluno={aluno}",
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.42"})
        assert r.status_code == 200, (r.status_code, r.text)
        # classificacao sem ser admin: 403 e nao queima cota do IP
        r = client.post(f"/acervo/classificacao?aluno={aluno}",
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.43"})
        assert r.status_code == 403, (r.status_code, r.text)
        r = client.post(f"/acervo/saneamento?aluno={aluno}",
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.43"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["acervo_pesado"] = 10
