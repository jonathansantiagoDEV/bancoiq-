"""Lote S-114/S-115/S-116 (medios backend M7/M11/M12 da auditoria).

S-114 M7: delete_import apagava o arquivo fisico gravado por digest,
  caminho compartilhado entre donos com o mesmo conteudo, sem checar
  outra linha SourceFile com o mesmo stored_path — o outro dono
  perdia reprocessar/preview. Correcao: so unlink se nenhuma outra
  linha usa o caminho.
S-115 M11: registrar_resposta aceitava questao needs_review/
  arquivada e contava correct com gabarito nao verificado,
  contaminando estatistica/revisao. Correcao: curadoria/arquivada
  recusada como fora do acervo; gabarito nao verificado grava a
  tentativa sem acertar/errar (is_correct None, sem revisao).
S-116 M12: simulado agrupava pela disciplina gravada sem
  corrigir_disciplina (efetiva das outras telas) e aceitava
  correct_option nao verificado na cota. Correcao: disciplina
  efetiva manda no pool/cota e so gabarito verificado entra.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s114-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Attempt, Question, SourceFile  # noqa: E402
from app.services import offline as offline_svc  # noqa: E402
from app.services import simulado as simulado_svc  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
DONO = "aluno:s114dono1"
OUTRO = "aluno:s114outro"


def _q(db, dono, **kw):
    base = dict(owner_id=dono, statement=kw.pop("statement", "enunciado"),
                subject="Direito Constitucional", correct_option="A",
                answer_verified=True)
    base.update(kw)
    q = Question(**base)
    db.add(q)
    db.flush()
    return q


def test_s114_apagar_importacao_preserva_arquivo_compartilhado():
    os.makedirs(os.environ["UPLOAD_DIR"], exist_ok=True)
    caminho = os.path.join(os.environ["UPLOAD_DIR"], "digest-compartilhado.pdf")
    with open(caminho, "wb") as fh:
        fh.write(b"%PDF-fake")
    db = SessionLocal()
    try:
        meu = SourceFile(owner_id=DONO, original_name="prova.pdf",
                         stored_path=caminho, mime_type="application/pdf",
                         sha256=uuid.uuid4().hex)
        dele = SourceFile(owner_id=OUTRO, original_name="prova.pdf",
                          stored_path=caminho, mime_type="application/pdf",
                          sha256=uuid.uuid4().hex)
        db.add_all([meu, dele])
        db.commit()
        meu_id, dele_id = meu.id, dele.id
    finally:
        db.close()
    r = client.delete(f"/imports/{meu_id}?aluno=s114dono1")
    assert r.status_code == 200, r.text
    assert os.path.exists(caminho), "arquivo do outro dono foi apagado"
    # Sem outra linha usando o caminho, apagar remove o fisico.
    r = client.delete(f"/imports/{dele_id}?aluno=s114outro")
    assert r.status_code == 200, r.text
    assert not os.path.exists(caminho)


def test_s115_tentativa_curadoria_arquivada_e_gabarito_nao_verificado():
    db = SessionLocal()
    try:
        curadoria = _q(db, DONO, statement="em curadoria", needs_review=True)
        arquivada = _q(db, DONO, statement="arquivada", arquivada=True)
        nao_verificada = _q(db, DONO, statement="gabarito nao verificado",
                            answer_verified=False)
        valida = _q(db, DONO, statement="valida")
        db.commit()
        ids = (curadoria.id, arquivada.id, nao_verificada.id, valida.id)
    finally:
        db.close()
    db = SessionLocal()
    try:
        for qid in ids[:2]:
            r = offline_svc.registrar_resposta(
                db, DONO, {"question_id": qid, "selected_option": "A",
                           "client_id": f"s115{qid:08d}abcd"})
            assert r["status"] == "recusada", r
        r = offline_svc.registrar_resposta(
            db, DONO, {"question_id": ids[2], "selected_option": "A",
                       "client_id": f"s115{ids[2]:08d}abcd"})
        assert r["status"] == "sincronizada", r
        assert r["is_correct"] is None, r
        r = offline_svc.registrar_resposta(
            db, DONO, {"question_id": ids[3], "selected_option": "A",
                       "client_id": f"s115{ids[3]:08d}abcd"})
        assert r["is_correct"] is True, r
        db.commit()
        gravadas = {a.question_id: a.is_correct for a in
                    db.query(Attempt).filter_by(owner_id=DONO).all()}
        assert ids[0] not in gravadas and ids[1] not in gravadas
        assert gravadas[ids[2]] is None and gravadas[ids[3]] is True
    finally:
        db.close()


def test_s116_simulado_disciplina_efetiva_e_gabarito_verificado():
    db = SessionLocal()
    try:
        # Gravada como Administrativo, prefixo diz Constitucional:
        # nas outras telas ela conta Constitucional; no simulado, idem.
        contaminada = _q(
            db, DONO, subject="Direito Administrativo",
            statement="Direito Constitucional - Direitos fundamentais - "
                      "enunciado unico s116")
        nao_verificada = _q(db, DONO, statement="unica nao verificada s116",
                            answer_verified=False)
        db.commit()
        cid, nid = contaminada.id, nao_verificada.id
    finally:
        db.close()
    db = SessionLocal()
    try:
        escolhidas, composicao = simulado_svc.montar(db, DONO, DONO)
        ids_escolhidas = [q.id for q, _bloco in escolhidas]
        assert nid not in ids_escolhidas, "gabarito nao verificado entrou"
        assert cid in ids_escolhidas
        detalhe = composicao["blocos"]["especificos"]["disciplinas"]
        assert detalhe["Direito Constitucional"]["montadas"] >= 1
        assert detalhe["Direito Administrativo"]["montadas"] == 0, detalhe
    finally:
        db.close()
