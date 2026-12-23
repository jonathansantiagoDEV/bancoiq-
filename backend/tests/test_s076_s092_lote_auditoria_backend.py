"""Lote auditoria backend 2026-12-23 (graves G1/G2/G3 + medios M3/M4).

S-076 (G1): teto de corpo furado com multipart forjado em rota JSON.
  O teto passa a valer tambem p/ multipart fora das rotas de upload
  que tem teto proprio em fluxo (/imports 40 MB, /mapas 15 MB,
  /edital/mapear 15 MB); nessas, o corpo inteiro ganha teto total
  (arquivo + campos) contado em fluxo, sem bufferizar na RAM.
S-077 (G2): /auth/reivindicar dava 500 inteiro se um client_id de
  Attempt ja existia na conta; colisao tratada como destaques/
  sessoes (copia do visitante sai, resto migra, sem duplicar).
S-090 (G3): seed/comentarios oficiais sobrescreviam correcao manual
  a cada boot, ressuscitavam apagada e apagavam tentativas de item
  fora do seed. Boot com mesmo SHA nao toca em nada; versao nova do
  seed so insere faltante e preenche vazio/placeholder (nunca
  sobrescreve, nunca apaga questao/tentativa); comentarios oficiais
  idem (so preenche vazio/placeholder).
S-091 (M3): MCP lia acervo base sem ativacao do banco pessoal.
S-092 (M4): MCP erros_recentes devolvia gabarito nao verificado.
(G3/M3/M4 nasceram S-078/079/080 na reserva; renumerados p/
S-090/088/089 porque a rodada frontend reservou S-078..S-086
no mesmo minuto.)
"""
import hashlib
import json
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s076-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main, mcp_connector  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (Attempt, BancoUsuario, ImportStatus, Question,  # noqa: E402
                        SourceFile, User)
from app.services import comentarios_oficiais, seed  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
MB = 1024 * 1024


def _conta(run, ip):
    r = client.post(
        "/auth/registrar",
        json={"email": f"s076-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"})
    assert r.status_code == 200, (r.status_code, r.text)
    return r.json()


# ---------------------------------------------------------------- S-076
def test_s076_multipart_forjado_rota_json_413():
    corpo = b'{"email":"a@b.com","senha":"' + b"x" * (3 * MB) + b'"}'
    r = client.post("/auth/entrar", content=corpo, headers={
        "Content-Type": "multipart/form-data; boundary=abc"})
    assert r.status_code == 413, (r.status_code, r.text[:200])


def test_s076_multipart_forjado_chunked_413():
    def pedacos():
        yield b"--abc\r\nContent-Disposition: form-data; name=\"x\"\r\n\r\n"
        for _ in range(3):
            yield b"x" * MB
        yield b"\r\n--abc--\r\n"

    r = client.post("/auth/entrar", content=pedacos(), headers={
        "Content-Type": "multipart/form-data; boundary=abc"})
    assert r.status_code == 413, (r.status_code, r.text[:200])


def test_s076_multipart_pequeno_rota_json_nao_e_413():
    r = client.post("/auth/entrar", files={"email": (None, "a@b.com")})
    assert r.status_code != 413, (r.status_code, r.text[:200])


def test_s076_upload_legitimo_imports_passa():
    texto = ("1. Enunciado de teste?\nA) um\nB) dois\nC) tres\nD) quatro\n"
             "E) cinco\nGabarito: A\n")
    r = client.post(f"/imports?aluno=s076v{uuid.uuid4().hex[:8]}",
                    files={"file": ("teste.txt", texto, "text/plain")},
                    headers={"x-forwarded-for": "1.2.3.4, 9.9.9.76"})
    assert r.status_code != 413, (r.status_code, r.text[:300])


def test_s076_imports_corpo_acima_do_teto_total_413_chunked():
    # Teto total da rota = arquivo (max_upload_mb) + folga de campos.
    # Com max_upload_mb=1, campo de texto de 3 MB (chunked, sem
    # Content-Length) tem de cair no 413 do middleware, nao parsear
    # inteiro na RAM nem chegar no handler.
    original = main.settings.max_upload_mb
    main.settings.max_upload_mb = 1
    try:
        boundary = "----s076"
        cab = (f"--{boundary}\r\nContent-Disposition: form-data; "
               f"name=\"banca\"\r\n\r\n").encode()
        fim = (f"\r\n--{boundary}\r\nContent-Disposition: form-data; "
               f"name=\"file\"; filename=\"t.txt\"\r\n"
               f"Content-Type: text/plain\r\n\r\noi\r\n--{boundary}--\r\n").encode()

        def pedacos():
            yield cab
            for _ in range(3):
                yield b"x" * MB
            yield fim

        r = client.post(f"/imports?aluno=s076v{uuid.uuid4().hex[:8]}", content=pedacos(),
                        headers={"Content-Type":
                                 f"multipart/form-data; boundary={boundary}",
                                 "x-forwarded-for": "1.2.3.4, 9.9.9.77"})
        assert r.status_code == 413, (r.status_code, r.text[:300])
    finally:
        main.settings.max_upload_mb = original


# ---------------------------------------------------------------- S-077
def test_s077_reivindicar_colisao_client_id_nao_500():
    run = uuid.uuid4().hex[:8]
    conta = _conta(run, "9.9.9.78")
    headers = {"authorization": f"Bearer {conta['token']}"}
    uid = conta["usuario"]["id"] if "usuario" in conta else conta["id"]
    aparelho = f"{run}aparelho"
    db = SessionLocal()
    try:
        q = Question(owner_id="local-dev", statement="Q colisao?",
                     option_a="a", option_b="b", correct_option="A",
                     answer_verified=True)
        db.add(q)
        db.flush()
        # mesma tentativa (client_id) ja sincronizada logado e no visitante
        db.add(Attempt(owner_id=f"user:{uid}", client_id=f"{run}-x",
                       question_id=q.id, selected_option="A", is_correct=True))
        db.add(Attempt(owner_id=f"aluno:{aparelho}", client_id=f"{run}-x",
                       question_id=q.id, selected_option="A", is_correct=True))
        # tentativa so do visitante: tem de migrar
        db.add(Attempt(owner_id=f"aluno:{aparelho}", client_id=f"{run}-y",
                       question_id=q.id, selected_option="B", is_correct=False))
        # tentativa sem client_id do visitante: migra tambem
        db.add(Attempt(owner_id=f"aluno:{aparelho}", client_id=None,
                       question_id=q.id, selected_option="A", is_correct=True))
        db.commit()
        qid = q.id
    finally:
        db.close()

    r = client.post("/auth/reivindicar", headers=headers,
                    json={"aluno": aparelho})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    assert r.json()["movidas"] == 2, r.json()

    db = SessionLocal()
    try:
        da_conta = db.query(Attempt).filter_by(owner_id=f"user:{uid}",
                                               question_id=qid).all()
        do_visitante = db.query(Attempt).filter_by(
            owner_id=f"aluno:{aparelho}", question_id=qid).all()
        assert sorted(a.client_id or "" for a in da_conta) == \
            ["", f"{run}-x", f"{run}-y"], [a.client_id for a in da_conta]
        assert do_visitante == []
    finally:
        db.close()

    # repetir nao duplica nem 500
    r = client.post("/auth/reivindicar", headers=headers,
                    json={"aluno": aparelho})
    assert r.status_code == 200 and r.json()["movidas"] == 0, r.text[:300]


# ---------------------------------------------------------------- S-090
def _seed_item0():
    items = json.loads(seed.SEED_PATH.read_text(encoding="utf-8"))
    return items[0], hashlib.sha256(seed.SEED_PATH.read_bytes()).hexdigest()


def _marcador(db, owner, sha):
    m = SourceFile(owner_id=owner, original_name=seed.SEED_NAME,
                   stored_path=str(seed.SEED_PATH),
                   mime_type="application/json", sha256=sha,
                   extracted_text="", status=ImportStatus.completed)
    db.add(m)
    db.flush()
    return m


def test_s090_boot_mesmo_sha_nao_toca_em_nada():
    item, digest = _seed_item0()
    owner = f"s090-boot-{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        m = _marcador(db, owner, digest)
        # questao do seed com correcao manual completa
        q = Question(owner_id=owner, source_file_id=m.id,
                     source_question_number=str(item["id"]),
                     subject="Disciplina Corrigida", topic="Topico Corrigido",
                     statement="Enunciado corrigido a mao.",
                     option_a="a1", option_b="b1", option_c="c1",
                     option_d="d1", option_e="e1", correct_option="E",
                     explanation="Comentario corrigido a mao.",
                     legal_basis="CF art. 5o", answer_verified=True,
                     needs_review=True, review_reasons="conferir")
        db.add(q)
        db.flush()
        db.add(Attempt(owner_id="user:999", client_id=f"s090-a-{uuid.uuid4().hex[:8]}",
                       question_id=q.id, selected_option="E", is_correct=True))
        db.commit()
        qid, total_antes = q.id, db.query(Question).filter_by(owner_id=owner).count()

        r = seed.ensure_seed(db, owner)
        assert r["applied"] is False, r
        q2 = db.get(Question, qid)
        assert (q2.subject, q2.topic, q2.statement, q2.correct_option,
                q2.explanation, q2.legal_basis, q2.needs_review,
                q2.review_reasons) == (
            "Disciplina Corrigida", "Topico Corrigido",
            "Enunciado corrigido a mao.", "E",
            "Comentario corrigido a mao.", "CF art. 5o", True, "conferir")
        # apagada nao ressuscita: total igual (331 faltantes nao entram no boot)
        assert db.query(Question).filter_by(owner_id=owner).count() == total_antes
        assert db.query(Attempt).filter_by(question_id=qid).count() == 1
    finally:
        db.close()


def test_s090_seed_novo_so_preenche_vazio_e_nunca_apaga():
    item, _digest = _seed_item0()
    owner = f"s090-novo-{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        m = _marcador(db, owner, "0" * 64)  # SHA antigo: versao nova do seed
        # correcao manual no item 0, com explanation vazia (preenchivel)
        q = Question(owner_id=owner, source_file_id=m.id,
                     source_question_number=str(item["id"]),
                     subject="Disciplina Corrigida", topic="Topico Corrigido",
                     statement="Enunciado corrigido a mao.",
                     option_a="a1", option_b="b1", option_c="c1",
                     option_d="d1", option_e="e1", correct_option="E",
                     explanation="", legal_basis="CF art. 5o",
                     answer_verified=False, needs_review=True,
                     review_reasons="conferir")
        # questao que saiu do seed (numero inexistente) com tentativa
        orfa = Question(owner_id=owner, source_file_id=m.id,
                        source_question_number="Q9999-fora-do-seed",
                        subject="X", topic="Y", statement="Fora do seed.",
                        option_a="a", option_b="b", correct_option="A")
        db.add_all([q, orfa])
        db.flush()
        db.add(Attempt(owner_id="user:999", client_id=f"s090-b-{uuid.uuid4().hex[:8]}",
                       question_id=orfa.id, selected_option="A",
                       is_correct=True))
        db.commit()
        qid, orfa_id = q.id, orfa.id

        r = seed.ensure_seed(db, owner)
        assert r["applied"] is True, r
        q2 = db.get(Question, qid)
        # manual preservado; vazio preenchido; curadoria nao limpada
        assert q2.subject == "Disciplina Corrigida"
        assert q2.topic == "Topico Corrigido"
        assert q2.statement == "Enunciado corrigido a mao."
        assert q2.correct_option == "E"
        assert q2.explanation == (item.get("comentario") or "")
        assert q2.legal_basis == "CF art. 5o"
        assert q2.needs_review is True and q2.review_reasons == "conferir"
        assert q2.answer_verified is False  # gabarito diverge do seed: nao mexe
        # fora do seed: questao e tentativa ficam
        assert db.get(Question, orfa_id) is not None
        assert db.query(Attempt).filter_by(question_id=orfa_id).count() == 1
        # faltantes do seed novo entraram
        assert db.query(Question).filter_by(owner_id=owner).count() >= 332
    finally:
        db.close()


def test_s090_comentarios_nao_sobrescrevem_correcao_manual():
    owner = f"s090-comentarios-{uuid.uuid4().hex[:8]}"
    item = {"orgao": "TJ Teste", "ano": 2019, "nivel": "superior",
            "enunciado": "Enunciado oficial de teste sobre principios "
                         "da administracao publica brasileira vigente",
            "alts": {"A": "alternativa certa oficial", "B": "outra"},
            "gab": "A", "comentario": "Comentario do catalogo oficial.",
            "assunto": "Assunto Catalogo", "disciplina": "Direito Administrativo"}
    db = SessionLocal()
    try:
        manual = Question(
            owner_id=owner, fonte="oficial_fcc", orgao="TJ Teste", year=2019,
            nivel="superior", subject="Disciplina Corrigida",
            topic="Topico Corrigido",
            statement="Enunciado oficial de teste sobre principios "
                      "da administracao publica brasileira vigente",
            option_a="alternativa certa oficial", option_b="outra",
            correct_option="A", explanation="Comentario corrigido a mao.")
        db.add(manual)
        db.commit()
        mid = manual.id
        original = comentarios_oficiais.carregar
        comentarios_oficiais.carregar = lambda: [item]
        try:
            comentarios_oficiais.aplicar(db, owner)
        finally:
            comentarios_oficiais.carregar = original
        q = db.get(Question, mid)
        assert q.explanation == "Comentario corrigido a mao."
        assert q.topic == "Topico Corrigido"
        assert q.subject == "Disciplina Corrigida"
        assert q.statement.startswith("Enunciado oficial")

        # vazio/placeholder preenche (questao recem-importada); a manual
        # sai antes p/ o casamento continuar inequivoco
        db.delete(db.get(Question, mid))
        db.commit()
        nova = Question(
            owner_id=owner, fonte="oficial_fcc", orgao="TJ Teste", year=2019,
            nivel="superior", subject="A classificar", topic="Não classificado",
            statement="Enunciado oficial de teste sobre principios "
                      "da administracao publica brasileira vigente",
            option_a="alternativa certa oficial", option_b="outra",
            correct_option="A", explanation="")
        db.add(nova)
        db.commit()
        nid = nova.id
        comentarios_oficiais.carregar = lambda: [item]
        try:
            comentarios_oficiais.aplicar(db, owner)
        finally:
            comentarios_oficiais.carregar = original
        q = db.get(Question, nid)
        assert q.explanation == "Comentario do catalogo oficial."
        assert q.topic == "Assunto Catalogo"
    finally:
        db.close()


# ---------------------------------------------------------------- S-091/080
def _usuario(db, run):
    u = User(email=f"s091-{run}@exemplo.com", password_hash="x", name="T")
    db.add(u)
    db.flush()
    return u


def test_s091_mcp_base_so_com_ativacao():
    run = uuid.uuid4().hex[:8]
    db = SessionLocal()
    try:
        u = _usuario(db, run)
        base = Question(owner_id="local-dev", subject=f"Base{run}",
                        topic="T", statement="Questao da base?",
                        option_a="a", option_b="b", correct_option="A",
                        answer_verified=True)
        pessoal = Question(owner_id=f"user:{u.id}", subject=f"Base{run}",
                           topic="T", statement="Questao pessoal?",
                           option_a="a", option_b="b", correct_option="A",
                           answer_verified=True)
        db.add_all([base, pessoal])
        db.commit()
        r = mcp_connector._ferramenta_questoes(
            db, u, {"disciplina": f"Base{run}", "limite": 10})
        enunciados = [q["enunciado"] for q in r["questoes"]]
        assert enunciados == ["Questao pessoal?"], enunciados
        db.add(BancoUsuario(owner_id=f"user:{u.id}", base_ativada=True))
        db.commit()
        r = mcp_connector._ferramenta_questoes(
            db, u, {"disciplina": f"Base{run}", "limite": 10})
        enunciados = sorted(q["enunciado"] for q in r["questoes"])
        assert enunciados == ["Questao da base?", "Questao pessoal?"], enunciados
    finally:
        db.close()


def test_s092_mcp_erros_sem_gabarito_nao_verificado():
    run = uuid.uuid4().hex[:8]
    db = SessionLocal()
    try:
        u = _usuario(db, run)
        duvidosa = Question(owner_id=f"user:{u.id}", subject="X", topic="T",
                            statement="Em curadoria?", option_a="a",
                            option_b="b", correct_option="B",
                            answer_verified=False, needs_review=True,
                            explanation="comentario duvidoso")
        certa = Question(owner_id=f"user:{u.id}", subject="X", topic="T",
                         statement="Verificada?", option_a="a", option_b="b",
                         correct_option="A", answer_verified=True,
                         explanation="comentario conferido")
        db.add_all([duvidosa, certa])
        db.flush()
        db.add(Attempt(owner_id=f"user:{u.id}", client_id=f"{run}-1",
                       question_id=duvidosa.id, selected_option="A",
                       is_correct=False))
        db.add(Attempt(owner_id=f"user:{u.id}", client_id=f"{run}-2",
                       question_id=certa.id, selected_option="B",
                       is_correct=False))
        db.commit()
        r = mcp_connector._ferramenta_erros(db, u, {"limite": 10})
        por_enunciado = {e["enunciado"]: e for e in r["erros"]}
        assert "gabarito" not in por_enunciado["Em curadoria?"], por_enunciado
        assert "comentario" not in por_enunciado["Em curadoria?"]
        assert por_enunciado["Verificada?"]["gabarito"] == "A"
    finally:
        db.close()


if __name__ == "__main__":
    test_s076_multipart_forjado_rota_json_413()
    test_s076_multipart_forjado_chunked_413()
    test_s076_multipart_pequeno_rota_json_nao_e_413()
    test_s076_upload_legitimo_imports_passa()
    test_s076_imports_corpo_acima_do_teto_total_413_chunked()
    test_s077_reivindicar_colisao_client_id_nao_500()
    test_s090_boot_mesmo_sha_nao_toca_em_nada()
    test_s090_seed_novo_so_preenche_vazio_e_nunca_apaga()
    test_s090_comentarios_nao_sobrescrevem_correcao_manual()
    test_s091_mcp_base_so_com_ativacao()
    test_s092_mcp_erros_sem_gabarito_nao_verificado()
    print("S-076/S-077/S-090/S-091/S-092 ok")
