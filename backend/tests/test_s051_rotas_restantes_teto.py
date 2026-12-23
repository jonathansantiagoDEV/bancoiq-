"""S-051: rotas restantes sem teto.

Ultima varredura das 82 rotas: gabarito da Curadoria (escrita +
commit em loop), refresh da Lei seca (admin, mas forca download
externo a cada chamada), PUT fonte da Lei seca (admin, grava texto
sem limite de tamanho / dispara refresh), questoes/banco publico
(varre o banco de ineditas sem login), classificacao GET (admin,
le relatorio guardado), auth/eu (consulta sessao+conta), auth/termos
(texto integral) e imports/status nao tinham teto nenhum; visitante
trocando ?aluno= escapava de cota por dono.

Ja tinham freio e ficam como estao: attempts/sincronizar (teto de
tentativa nova S-024 + lote limitado), auth/entrar (freio de
falhas), recuperar-senha (freio de pedidos) e /health (estatico,
monitoramento nao pode tomar 429).

Tetos generosos p/ uso real (front conferido): gabarito 600/h
(1 clique por questao na Curadoria), lei_refresh 60/h e
lei_fonte 60/h pela conta admin, questoes_banco 600/h pelo IP
real (rota publica), classificacao_leitura 300/h, auth_eu 1200/h
pela conta (1x por carga), termos_leitura 600/h e
imports_status 600/h pelo IP real. 403/404 nao queimam cota.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s051-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question  # noqa: E402

client = TestClient(app)
ALUNO = "aparelho-s051"


def _cab(ip):
    return {"x-forwarded-for": f"1.2.3.4, {ip}"}


def _confere(recurso, teto, chamada, ip, status_ok=200):
    assert main._LIMITES_USO[recurso] == teto
    main._LIMITES_USO[recurso] = 2
    try:
        for _ in range(2):
            r = chamada(ip)
            assert r.status_code == status_ok, (recurso, r.status_code, r.text)
        r = chamada(ip)
        assert r.status_code == 429, (recurso, r.status_code, r.text)
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = chamada(outro)
        assert r.status_code == status_ok, (recurso, r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def _questao():
    db = SessionLocal()
    q = Question(owner_id=f"aluno:{ALUNO}", statement="Enunciado?",
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E")
    db.add(q)
    db.commit()
    qid = q.id
    db.close()
    return qid


def test_gabarito_e_banco_visitante_por_ip():
    qid = _questao()
    _confere("gabarito_curadoria", 600,
             lambda ip: client.post(
                 f"/acervo/problemas/{qid}/gabarito?aluno={ALUNO}",
                 json={"letra": "A"}, headers=_cab(ip)),
             "9.9.11.10")
    _confere("questoes_banco", 600,
             lambda ip: client.post(
                 "/lei-seca/cf88/questoes/banco",
                 json={"articles": "5", "quantidade": 5},
                 headers=_cab(ip)),
             "9.9.11.20")


def test_gets_triviais_por_ip():
    _confere("termos_leitura", 600,
             lambda ip: client.get("/auth/termos", headers=_cab(ip)),
             "9.9.11.30")
    _confere("imports_status", 600,
             lambda ip: client.get("/imports/status", headers=_cab(ip)),
             "9.9.11.40")


def test_conta_admin_e_eu_pela_conta():
    # primeira conta = admin (fallback menor id, sem ADMIN_EMAILS)
    r = client.post(
        "/auth/registrar",
        json={"email": "s051@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers=_cab("9.9.11.50"))
    assert r.status_code in (200, 201), (r.status_code, r.text)
    token = r.json().get("token")
    assert token, r.text
    cab = {"Authorization": f"Bearer {token}"}

    def pela_conta(recurso, teto, chamada):
        assert main._LIMITES_USO[recurso] == teto
        main._LIMITES_USO[recurso] = 2
        try:
            for _ in range(2):
                r = chamada()
                assert r.status_code == 200, (recurso, r.status_code, r.text)
            r = chamada()
            assert r.status_code == 429, (recurso, r.status_code, r.text)
        finally:
            main._LIMITES_USO[recurso] = teto

    pela_conta("auth_eu", 1200, lambda: client.get("/auth/eu", headers=cab))
    pela_conta("classificacao_leitura", 300,
               lambda: client.get("/acervo/classificacao", headers=cab))
    pela_conta("lei_fonte", 60,
               lambda: client.put("/lei-seca/cepb", headers=cab,
                                  json={"content": "Art. 1o texto de teste."}))
    # refresh: nao baixar de verdade no teste; 404 de norma
    # inexistente nao queima, e o teto existe com o valor certo
    assert main._LIMITES_USO["lei_refresh"] == 60
    main._LIMITES_USO["lei_refresh"] = 2
    try:
        for _ in range(3):
            r = client.post("/lei-seca/nao-existe/refresh", headers=cab)
            assert r.status_code == 404, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["lei_refresh"] = 60
