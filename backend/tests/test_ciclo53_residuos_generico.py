"""Ciclo 53: classificacao/etiquetas/disciplinas genericas sem resquicio DPE."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-c53-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from fastapi.testclient import TestClient
from app.main import app
from app.services import curadoria, metadados

client = TestClient(app)

def test_classificacao_generica_preserva_disciplina():
    for disc in ("Matematica", "Direito Penal", "Historia", "Administracao", "Legislacao"):
        assert curadoria.classificar(disc, "", "Enunciado qualquer?", generico=True) == disc
    # preset/base mantem taxonomia DPE
    assert curadoria.classificar("Legislacao", "", "x") == "Legislação da Defensoria"

def test_etiquetas_genericas_e_legado():
    assert metadados.normalizar_fonte("oficial") == "oficial"
    assert metadados.normalizar_fonte("material") == "material"
    assert metadados.normalizar_fonte("oficial_fcc") == "oficial_fcc"
    m = metadados.montar_metadados(banca="CEBRASPE", prova_oficial=True)
    assert m["fonte"] == "oficial" and m["prova_oficial"] is True
    m2 = metadados.montar_metadados(banca="FCC", prova_oficial=True)
    assert m2["fonte"] == "oficial_fcc"

def test_disciplinas_conta_nova_vazia():
    r = client.post("/auth/registrar", json={"email": "nova@c53.test", "senha": "senha-forte-123", "nome": "Nova"})
    # primeira conta e principal; segunda e generica
    r2 = client.post("/auth/registrar", json={"email": "nova2@c53.test", "senha": "senha-forte-123", "nome": "Nova2"})
    h = {"Authorization": f"Bearer {r2.json()['token']}"}
    assert client.get("/disciplinas", headers=h).json() == []
