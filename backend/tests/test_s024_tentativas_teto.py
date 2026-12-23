"""S-024: responder questao sem teto enchia o banco.

POST /attempts nao tinha limite e /attempts/sincronizar aceitava lote
de 500 repetido sem parar: cada client_id novo grava Attempt + revisao
espacada + card de erro. Visitante troca de id, entao a chave e o IP
real (padrao S-021/S-022/S-023); logado, a conta. Correcao: teto de
tentativas NOVAS por hora generoso p/ estudo real (2000: lote offline
de 500 x4). Duplicada e recusada nao queimam cota. No lote, o que
passa do teto volta como recusada com motivo (o aparelho mantem a
resposta e sobe depois), sem derrubar o lote inteiro.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s024-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question  # noqa: E402

client = TestClient(app)


def _questao(dono):
    with SessionLocal() as db:
        q = Question(owner_id=f"aluno:{dono}", subject="Direito Constitucional",
                     topic="Fundamentais", correct_option="A",
                     nivel="medio", statement="Questao de teste S-024")
        db.add(q)
        db.commit()
        return q.id


def _responder(aluno, qid, cid, ip):
    return client.post(
        f"/attempts?aluno={aluno}",
        json={"question_id": qid, "selected_option": "A", "client_id": cid},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def test_teto_tentativas_novas_por_ip_real():
    run = uuid.uuid4().hex[:8]
    aluno = f"visitante-{run}"
    qid = _questao(aluno)
    main._uso_recente.clear()
    assert main._LIMITES_USO["tentativa_nova"] == 2000
    main._LIMITES_USO["tentativa_nova"] = 3
    try:
        # recusada (questao fora do acervo) nao queima cota
        for i in range(5):
            r = _responder(aluno, 999999, f"rec-{run}-{i}", "9.9.9.5")
            assert r.status_code == 404, (r.status_code, r.text)
        for i in range(3):
            r = _responder(aluno, qid, f"ok-{run}-{i}", "9.9.9.5")
            assert r.status_code == 200, (r.status_code, r.text)
        # duplicada nao queima nem e barrada pelo teto estourado
        r = _responder(aluno, qid, f"ok-{run}-0", "9.9.9.5")
        assert r.status_code == 200 and r.json()["duplicada"], r.text
        # nova alem do teto: recusada com motivo, sem gravar
        r = _responder(aluno, qid, f"extra-{run}", "9.9.9.5")
        assert r.status_code == 400 and "Limite" in r.text, r.text
        # trocar o id de visitante nao zera o balde: chave e o IP real
        outro = f"visitante-{run}-outro"
        qid2 = _questao(outro)
        r = _responder(outro, qid2, f"extra2-{run}", "9.9.9.5")
        assert r.status_code == 400, r.text
        # outro IP responde normal
        r = _responder(outro, qid2, f"extra2-{run}", "8.8.8.5")
        assert r.status_code == 200, r.text
    finally:
        main._LIMITES_USO["tentativa_nova"] = 2000
        main._uso_recente.clear()


def test_lote_sincronizar_parcial_sem_derrubar():
    run = uuid.uuid4().hex[:8]
    aluno = f"visitante-{run}"
    qid = _questao(aluno)
    main._uso_recente.clear()
    main._LIMITES_USO["tentativa_nova"] = 2
    try:
        respostas = [{"question_id": qid, "selected_option": "B",
                      "client_id": f"lote-{run}-{i}"} for i in range(4)]
        r = client.post(f"/attempts/sincronizar?aluno={aluno}",
                        json={"respostas": respostas},
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.6"})
        assert r.status_code == 200, (r.status_code, r.text)
        corpo = r.json()
        assert corpo["sincronizadas"] == 2, corpo
        assert len(corpo["recusadas"]) == 2, corpo
        assert all("Limite" in x["motivo"] for x in corpo["recusadas"]), corpo
    finally:
        main._LIMITES_USO["tentativa_nova"] = 2000
        main._uso_recente.clear()
