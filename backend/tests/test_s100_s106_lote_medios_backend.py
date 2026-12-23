"""Lote medios backend auditoria 2026-12-23 (S-100..S-106).

S-100 (M1): SMTP STARTTLS (e 465) sem verificar certificado.
S-101 (M9): senha sem teto ia inteira p/ o scrypt (cadastro/login).
S-102 (M10): PUT /estado commitava e podia responder 429 da cota
  de leitura (escrita salva com cara de falha; escrita queimava leitura).
S-103 (M8): nome/content-type longos na importacao gravados sem
  truncar -> 500 no Postgres (String 255/120).
S-104 (M13): Hoje cortava a fila em 180min fixos ignorando horasDia.
S-105 (M14): regra ampla do CDC retornava sugestao antes das
  regras especificas (publicidade/vicio/etc nunca alcancadas).
S-106 (M15): gabarito CERTO/ERRADO com alternativas A/B ja
  Certo/Errado se perdia (correct=None, cai na Curadoria).
"""
import os
import ssl
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s100-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import SourceFile, User  # noqa: E402
from app.services import ai_extract, auth as auth_svc, classificacao, cockpit  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _conta(ip):
    run = uuid.uuid4().hex[:8]
    r = client.post(
        "/auth/registrar",
        json={"email": f"s100-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"})
    assert r.status_code == 200, (r.status_code, r.text)
    return r.json()


# ---------------------------------------------------------------- S-100
def test_s100_smtp_verifica_certificado(monkeypatch=None):
    capturado = {}

    class FakeSMTP:
        def __init__(self, host, porta, timeout=None, context=None):
            capturado["context"] = context

        def starttls(self, context=None):
            capturado["starttls_context"] = context

        def login(self, *a):
            pass

        def send_message(self, msg):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    s = auth_svc.settings
    antigo = (s.smtp_host, s.smtp_port, s.smtp_user, s.smtp_password,
              s.smtp_from, s.app_url)
    smtp_antigo, ssl_antigo = auth_svc.smtplib.SMTP, auth_svc.smtplib.SMTP_SSL
    try:
        s.smtp_host, s.smtp_user, s.smtp_password = "smtp.exemplo.com", "u", "p"
        s.smtp_from, s.app_url = "de@exemplo.com", "https://exemplo.com"
        auth_svc.smtplib.SMTP = FakeSMTP
        auth_svc.smtplib.SMTP_SSL = FakeSMTP
        user = User(email="alguem@exemplo.com")
        for porta in (587, 465):
            capturado.clear()
            s.smtp_port = porta
            assert auth_svc.enviar_email_reset(user, "token-teste") is True
            ctx = capturado.get("starttls_context") or capturado.get("context")
            assert ctx is not None, f"porta {porta}: sem contexto TLS"
            assert ctx.verify_mode == ssl.CERT_REQUIRED, (porta, ctx.verify_mode)
            assert ctx.check_hostname is True, porta
    finally:
        (s.smtp_host, s.smtp_port, s.smtp_user, s.smtp_password,
         s.smtp_from, s.app_url) = antigo
        auth_svc.smtplib.SMTP, auth_svc.smtplib.SMTP_SSL = smtp_antigo, ssl_antigo


# ---------------------------------------------------------------- S-101
def test_s101_senha_gigante_recusada_sem_scrypt():
    gigante = "x" * 5000
    run = uuid.uuid4().hex[:8]
    r = client.post("/auth/registrar", json={
        "email": f"s101-{run}@exemplo.com", "senha": gigante,
        "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.98"})
    assert r.status_code == 400, (r.status_code, r.text[:200])
    # login com senha gigante: 401 generico (nunca 200/500)
    conta = _conta("9.9.9.99")
    r = client.post("/auth/entrar", json={
        "email": conta["usuario"]["email"], "senha": gigante})
    assert r.status_code == 401, (r.status_code, r.text[:200])
    # conferir_senha nao chama scrypt com entrada gigante
    guardado = auth_svc.hash_senha("senha-normal-1")
    assert auth_svc.conferir_senha("senha-normal-1", guardado) is True
    assert auth_svc.conferir_senha(gigante, guardado) is False
    # senha longa mas legitima (<= teto) continua funcionando
    longa = "a" * 200
    h = auth_svc.hash_senha(longa)
    assert auth_svc.conferir_senha(longa, h) is True


# ---------------------------------------------------------------- S-102
def test_s102_put_estado_nao_queima_nem_responde_429_de_leitura():
    conta = _conta("9.9.9.97")
    uid = conta["usuario"]["id"]
    headers = {"Authorization": f"Bearer {conta['token']}"}
    # esgota a cota de leitura da conta
    chave = f"estado_leitura|user:{uid}"
    main._uso_recente[chave] = [time.time()] * main._LIMITES_USO["estado_leitura"]
    try:
        r = client.get("/estado", headers=headers)
        assert r.status_code == 429, (r.status_code, r.text[:200])
        r = client.put("/estado", headers=headers, json={"itens": {
            "bancoiq_mural": {"valor": {"texto": "oi"},
                              "atualizadoEm": 9999999999999}}})
        # escrita valida nao pode responder 429 depois de commitar
        assert r.status_code == 200, (r.status_code, r.text[:300])
        assert r.json()["itens"]["bancoiq_mural"]["valor"] == {"texto": "oi"}
        # e nao queimou leitura (continua exatamente no teto)
        assert len(main._uso_recente[chave]) == main._LIMITES_USO["estado_leitura"]
    finally:
        main._uso_recente.pop(chave, None)


# ---------------------------------------------------------------- S-103
def test_s103_importacao_nome_e_mime_longos_truncados():
    texto = ("1. Enunciado de teste longo?\nA) um\nB) dois\nC) tres\n"
             "D) quatro\nE) cinco\nGabarito: A\n")
    nome = "a" * 300 + ".txt"
    mime = "text/plain; " + "x" * 300
    aluno = f"s103v{uuid.uuid4().hex[:8]}"
    r = client.post(f"/imports?aluno={aluno}",
                    files={"file": (nome, texto, mime)},
                    headers={"x-forwarded-for": "1.2.3.4, 9.9.9.96"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    db = SessionLocal()
    try:
        rec = db.query(SourceFile).filter_by(owner_id=f"aluno:{aluno}").first()
        assert rec is not None
        assert len(rec.original_name) <= 255, len(rec.original_name)
        assert rec.original_name.endswith(".txt"), rec.original_name[-10:]
        assert len(rec.mime_type) <= 120, len(rec.mime_type)
    finally:
        db.close()


# ---------------------------------------------------------------- S-104
def test_s104_hoje_respeita_meta_horas_dia():
    itens = [{"titulo": str(i), "minutos": 50} for i in range(6)]
    # meta 1h: fila fecha em ~60, nao 180
    fila, total = cockpit._fechar_fila([dict(i) for i in itens], 60)
    assert total <= 70, (total, fila)
    assert len(fila) < 6
    # meta 5h: nao corta em 180
    fila, total = cockpit._fechar_fila([dict(i) for i in itens], 300)
    assert total == 300 and len(fila) == 6, (total, fila)
    # sem meta: comportamento atual (180) preservado
    fila, total = cockpit._fechar_fila([dict(i) for i in itens], None)
    assert total == 180, (total, fila)
    # meta 3h (John): identico ao de hoje
    fila, total = cockpit._fechar_fila([dict(i) for i in itens], 180)
    assert total == 180, (total, fila)


# ---------------------------------------------------------------- S-105
def test_s105_cdc_regra_especifica_vence_ampla():
    r = classificacao.classificar_questao(
        "Direito do Consumidor", "A classificar",
        "A publicidade enganosa feita pelo fornecedor ao consumidor "
        "configura pratica abusiva segundo o CDC.")
    assert r is not None
    disc, assunto, evidencia = r
    assert assunto == "Práticas abusivas e publicidade enganosa", r
    assert evidencia == "regra:assunto", r
    # vicio/defeito tambem alcancavel mesmo citando consumidor/produto
    r = classificacao.classificar_questao(
        "Direito do Consumidor", "A classificar",
        "O consumidor comprou produto com vicio de qualidade; o "
        "fornecedor nao sanou o defeito no prazo.")
    assert r is not None and r[1] == "Responsabilidade por vício e defeito", r
    # so regra ampla: continua sugestao, sem gravar como assunto forte
    r = classificacao.classificar_questao(
        "Direito do Consumidor", "A classificar",
        "O consumidor e o fornecedor sao sujeitos da relacao de consumo.")
    assert r is not None and r[2] == "sugestao:regra-ampla", r


# ---------------------------------------------------------------- S-106
def test_s106_certo_errado_com_ab_preenchidas_mantem_gabarito():
    saida = ai_extract._merge([{"questions": [
        {"number": 1, "statement": "Julgue o item a seguir sobre o tema.",
         "options": {"A": "Certo", "B": "Errado"}, "answer": "CERTO"},
        {"number": 2, "statement": "Julgue o item a seguir sobre outro tema.",
         "options": {"A": "Certo", "B": "Errado"}, "answer": "ERRADO"},
        {"number": 3, "statement": "Questao comum de multipla escolha aqui.",
         "options": {"A": "um", "B": "dois", "C": "tres"}, "answer": "B"},
    ], "answer_key": {}}])
    qs = {q["number"]: q for q in saida["questions"]}
    assert qs[1]["correct"] == "A", qs[1]
    assert qs[2]["correct"] == "B", qs[2]
    assert qs[3]["correct"] == "B", qs[3]
    assert saida["with_answer"] == 3, saida
    # gabarito CERTO sem A/B Certo/Errado nao inventa letra
    saida = ai_extract._merge([{"questions": [
        {"number": 1, "statement": "Julgue o item a seguir sobre o tema.",
         "options": {"A": "sim", "B": "nao"}, "answer": "CERTO"},
    ], "answer_key": {}}])
    assert saida["questions"][0]["correct"] is None, saida
