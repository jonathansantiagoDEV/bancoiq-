"""S-027: criar simulado sem teto repetia a montagem pesada.

POST /simulados retoma o que esta em andamento, mas abandonar e criar
de novo nao tinha limite: cada criacao varre o acervo inteiro em
montar() (todas as Question do dono/base) e grava Simulado + ate 60
SimuladoQuestao. Visitante troca de id, entao teto por dono nao
segura. Correcao: teto de simulados NOVOS por hora (simulado_novo,
logado pela conta, visitante pelo IP real), cobrado depois da
retomada e antes de montar; retomar o em andamento nao queima cota.
Uso legitimo abre poucos simulados por hora.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s027-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question, Simulado  # noqa: E402

client = TestClient(app)


def _questoes(aluno, n=3):
    with SessionLocal() as db:
        for i in range(n):
            # S-182: fixture respondível (S-116 exige gabarito
            # verificado; S-182 exige alternativa do gabarito)
            db.add(Question(owner_id=f"aluno:{aluno}",
                            subject="Direito Constitucional",
                            topic="Fundamentais", correct_option="A",
                            answer_verified=True,
                            option_a="certa", option_b="b",
                            nivel="medio",
                            statement=f"Questao de teste S-027 numero {i}"))
        db.commit()


def _criar(aluno, ip):
    return client.post(f"/simulados?aluno={aluno}", json={},
                       headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def _abandonar(aluno, simulado_id, ip):
    return client.post(f"/simulados/{simulado_id}/abandonar?aluno={aluno}",
                       headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def test_teto_de_simulados_novos_por_hora():
    run = uuid.uuid4().hex[:8]
    aluno = f"visitante-{run}"
    ip = "9.9.9.27"
    _questoes(aluno)
    main._uso_recente.clear()
    assert main._LIMITES_USO["simulado_novo"] == 30
    main._LIMITES_USO["simulado_novo"] = 2
    try:
        r1 = _criar(aluno, ip)
        assert r1.status_code == 200, (r1.status_code, r1.text)
        assert r1.json()["retomado"] is False
        # retomar o em andamento nao queima cota
        r = _criar(aluno, ip)
        assert r.status_code == 200 and r.json()["retomado"] is True, r.text
        assert r.json()["id"] == r1.json()["id"]
        # abandonar e criar outro: segunda criacao da hora
        assert _abandonar(aluno, r1.json()["id"], ip).status_code == 200
        r2 = _criar(aluno, ip)
        assert r2.status_code == 200 and r2.json()["retomado"] is False, r2.text
        # retomar continua valendo mesmo com o teto cheio
        r = _criar(aluno, ip)
        assert r.status_code == 200 and r.json()["retomado"] is True, r.text
        # terceiro simulado novo na hora: teto, sem gravar
        assert _abandonar(aluno, r2.json()["id"], ip).status_code == 200
        r3 = _criar(aluno, ip)
        assert r3.status_code == 429, (r3.status_code, r3.text)
        with SessionLocal() as db:
            total = (db.query(Simulado)
                     .filter_by(owner_id=f"aluno:{aluno}").count())
        assert total == 2, total
        # outro IP nao e afetado pelo teto deste
        r = _criar(aluno, "9.9.9.28")
        assert r.status_code == 200 and r.json()["retomado"] is False, r.text
    finally:
        main._LIMITES_USO["simulado_novo"] = 30
