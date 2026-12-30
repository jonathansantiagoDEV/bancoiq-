"""Ciclo 52: conta nova sem leis/questoes do acervo; cadastra as proprias.
Principal (Jon) e quem ja tinha base ativada preservados, nada apagado."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-c52-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import LegalText, Question, User
from app.services import auth as auth_svc

client = TestClient(app)

def _conta(email):
    r = client.post("/auth/registrar", json={"email": email, "senha": "senha-forte-123", "nome": "Teste"})
    assert r.status_code in (200, 201), r.text
    return r.json()

def test_conta_nova_zerada_e_principal_preservada():
    with SessionLocal() as db:
        db.add(Question(owner_id="local-dev", statement="Questao do acervo base?",
                        option_a="a", option_b="b", option_c="c", option_d="d",
                        correct_option="A", subject="Direito Constitucional",
                        answer_verified=True))
        db.add(LegalText(owner_id="local-dev", key="cf88",
                         content="Art. 1o Texto da lei do acervo."))
        db.commit()
    principal = _conta("principal@c52.test")
    nova = _conta("nova@c52.test")
    hp = {"Authorization": f"Bearer {principal['token']}"}
    hn = {"Authorization": f"Bearer {nova['token']}"}
    # principal ve acervo
    assert client.get("/lei-seca", headers=hp).json()
    assert client.get("/lei-seca/cf88", headers=hp).status_code == 200
    assert client.get("/banco/status", headers=hp).json()["questoes_base"] >= 1
    # nova zerada: sem leis, sem questoes base, sem ativar, sem catalogo
    assert client.get("/lei-seca", headers=hn).json() == []
    assert client.get("/lei-seca/cf88", headers=hn).status_code == 404
    st = client.get("/banco/status", headers=hn).json()
    assert st["questoes_base"] == 0 and st["total"] == 0 and not st["base_ativada"]
    assert client.post("/banco/ativar-base", headers=hn).status_code == 403
    assert client.get("/provas/catalogo", headers=hn).json()["total"] == 0
    # visitante tambem zerado
    assert client.get("/lei-seca?aluno=visitante-c52").json() == []
    # nova cadastra lei propria; outra nao ve
    r = client.post("/lei-seca", headers=hn, json={
        "titulo": "Lei do meu edital", "disciplina": "Matematica",
        "texto": "Art. 1o Texto da minha lei."})
    assert r.status_code == 201, r.text
    chave = r.json()["key"]
    assert client.get(f"/lei-seca/{chave}", headers=hn).status_code == 200
    assert client.get("/lei-seca", headers=hn).json()[0]["topics"][0]["key"] == chave
    outra = _conta("outra@c52.test")
    ho = {"Authorization": f"Bearer {outra['token']}"}
    assert client.get(f"/lei-seca/{chave}", headers=ho).status_code == 404
    assert client.get("/lei-seca", headers=ho).json() == []
    # nada apagado do acervo
    with SessionLocal() as db:
        assert db.query(Question).filter_by(owner_id="local-dev").count() == 1
        assert db.query(LegalText).filter_by(owner_id="local-dev").count() == 1

def test_simulado_generico_usa_disciplinas_do_usuario():
    from app.services import simulado as sim
    with SessionLocal() as db:
        uid = db.query(User).filter_by(email="nova@c52.test").first().id
        dono = f"user:{uid}"
        for i in range(6):
            db.add(Question(owner_id=dono, statement=f"Matematica {i}?",
                            option_a="a", option_b="b", option_c="c", option_d="d",
                            correct_option="A", subject="Matematica",
                            answer_verified=True))
        db.commit()
        escolhidas, comp = sim.montar(db, dono, [dono], formato="generico")
        assert len(escolhidas) == 6
        assert comp["formato"] == "generico"
        assert all(q.subject == "Matematica" for q, _ in escolhidas)
