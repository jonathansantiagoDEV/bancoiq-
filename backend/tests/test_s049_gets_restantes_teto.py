"""S-049: GETs pesados restantes sem teto.

Sessoes de estudo (resumo carrega TODAS as encerradas sem LIMIT),
simulados (atual devolve detalhe de 60 questoes e o front faz
polling de 5 s na tela de prova, ~720/h legitimo; historico monta
resumo de ate 30, cada um relendo os itens; {id} detalhe completo),
preview de importacao (carregava a linha inteira, extracted_text
incluido, so p/ conferir dono), arquivo de mapa (ate 15 MB em
fluxo), banco/status (2 contagens sobre o acervo) e sincronia
logada (estado devolve todas as chaves, ate 80 x 400 mil
caracteres; cronograma/cronometro idem, menores). Nenhum tinha
teto e visitante trocando ?aluno= escapava de cota por dono.

Tetos generosos p/ uso real: sessao_estudo_atual 1200/h,
sessao_estudo_resumo 600/h, sessao_estudo_historico 600/h,
simulado_atual 3600/h (polling 5 s + recargas, 2 abas),
simulados_historico 600/h, simulado_detalhe 600/h,
imports_preview 600/h, mapa_arquivo 300/h, banco_status 600/h,
cronograma_leitura/cronometro_leitura/estado_leitura 600/h
(logado pela conta, visitante pelo IP real). 404 de preview/
arquivo/detalhe nao queima cota.
"""

import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s049-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from datetime import timedelta  # noqa: E402

from app.models import MapaMental, Simulado, SourceFile  # noqa: E402


client = TestClient(app)


def _confere_teto(recurso, teto, url, ip, cab_extra=None, troca_id=True):
    assert main._LIMITES_USO[recurso] == teto
    main._LIMITES_USO[recurso] = 2
    try:
        cab = {"x-forwarded-for": f"1.2.3.4, {ip}", **(cab_extra or {})}
        for _ in range(2):
            r = client.get(url.format(aluno="aparelho-s049"), headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        # recurso preso ao dono: id trocado e 404 (nao queima), a
        # prova do teto e a 3a chamada do mesmo dono/IP
        terceiro = "outro-aparelho-s049" if troca_id else "aparelho-s049"
        r = client.get(url.format(aluno=terceiro), headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = client.get(url.format(aluno="aparelho-s049"),
                       headers={"x-forwarded-for": f"1.2.3.4, {outro}",
                                **(cab_extra or {})})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def test_tetos_sessoes_estudo_visitante_por_ip():
    _confere_teto("sessao_estudo_atual", 1200,
                  "/sessoes-estudo/atual?aluno={aluno}", "9.9.9.100")
    _confere_teto("sessao_estudo_resumo", 600,
                  "/sessoes-estudo/resumo?aluno={aluno}", "9.9.9.102")
    _confere_teto("sessao_estudo_historico", 600,
                  "/sessoes-estudo/historico?aluno={aluno}", "9.9.9.104")


def test_tetos_simulados_visitante_por_ip():
    _confere_teto("simulado_atual", 3600,
                  "/simulados/atual?aluno={aluno}", "9.9.9.106")
    _confere_teto("simulados_historico", 600,
                  "/simulados/historico?aluno={aluno}", "9.9.9.108")
    db = SessionLocal()
    sim = Simulado(owner_id="aluno:aparelho-s049", status="entregue",
                   prazo_em=datetime.utcnow() + timedelta(hours=3),
                   entregue_em=datetime.utcnow())
    db.add(sim)
    db.commit()
    sim_id = sim.id
    db.close()
    _confere_teto("simulado_detalhe", 600,
                  f"/simulados/{sim_id}?aluno={{aluno}}", "9.9.9.110", troca_id=False)


def test_tetos_preview_arquivo_banco_visitante_por_ip():
    db = SessionLocal()
    arq = SourceFile(owner_id="aluno:aparelho-s049", original_name="p.txt",
                     stored_path="p.txt", mime_type="text/plain",
                     sha256="a" * 64, extracted_text="texto da prova " * 100)
    mapa = MapaMental(owner_id="aluno:aparelho-s049", nome_original="m.png",
                      content_type="image/png", tamanho=4,
                      sha256="b" * 64, dados=b"PNG!")
    db.add_all([arq, mapa])
    db.commit()
    arq_id, mapa_id = arq.id, mapa.id
    db.close()
    _confere_teto("imports_preview", 600,
                  f"/imports/{arq_id}/preview?aluno={{aluno}}", "9.9.9.112", troca_id=False)
    _confere_teto("mapa_arquivo", 300,
                  f"/mapas/{mapa_id}/arquivo?aluno={{aluno}}", "9.9.9.114", troca_id=False)
    _confere_teto("banco_status", 600,
                  "/banco/status?aluno={aluno}", "9.9.9.116")
    # 404 nao queima cota nos tres com id
    for recurso, url in (
            ("imports_preview", "/imports/999999/preview?aluno={aluno}"),
            ("mapa_arquivo", "/mapas/999999/arquivo?aluno={aluno}"),
            ("simulado_detalhe", "/simulados/999999?aluno={aluno}")):
        main._LIMITES_USO[recurso] = 2
        try:
            cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.118"}
            for _ in range(3):
                r = client.get(url.format(aluno="aparelho-s049"), headers=cab)
                assert r.status_code == 404, (r.status_code, r.text)
        finally:
            main._LIMITES_USO[recurso] = {"imports_preview": 600,
                                          "mapa_arquivo": 300,
                                          "simulado_detalhe": 600}[recurso]


def test_tetos_sincronia_logada_pela_conta():
    r = client.post(
        "/auth/registrar",
        json={"email": "s049@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.120"})
    assert r.status_code in (200, 201), (r.status_code, r.text)
    token = r.json().get("token") or r.json().get("access_token")
    assert token, r.text
    cab = {"Authorization": f"Bearer {token}"}
    for recurso, url in (("cronograma_leitura", "/cronograma"),
                         ("cronometro_leitura", "/cronometro"),
                         ("estado_leitura", "/estado")):
        assert main._LIMITES_USO[recurso] == 600
        main._LIMITES_USO[recurso] = 2
        try:
            for _ in range(2):
                r = client.get(url, headers=cab)
                assert r.status_code == 200, (r.status_code, r.text)
            r = client.get(url, headers=cab)
            assert r.status_code == 429, (r.status_code, r.text)
        finally:
            main._LIMITES_USO[recurso] = 600
