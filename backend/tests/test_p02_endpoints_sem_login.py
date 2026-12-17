"""P0.2 — endpoints que gastam recurso sem login.

Sem token, /leitura/ler, /lei-seca/{key}/refresh, /lei-seca/{key}/questoes
e /lei-seca/{key}/questoes/stream NÃO podem gastar IA/áudio/download.
Com token válido funcionam dentro do limite; acima do limite, 429.
Refresh é só do admin (primeira conta). Visitante importa arquivo sem IA;
logado importa com IA. Mocks em tudo que custaria dinheiro. Só dados falsos.
Roda: python tests/test_p02_endpoints_sem_login.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p02-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app import main as main_mod  # noqa: E402
from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ai_extract, lei_seca, leitura_voz, questoes_geradas  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


GASTOS = {"audio": 0, "ia_questoes": 0, "download": 0, "ia_import": 0}


async def _ler_fake(texto):
    GASTOS["audio"] += 1
    return b"audio-falso", "audio/mpeg"


def _gerar_fake(*a, **k):
    GASTOS["ia_questoes"] += 1
    return {"questions": [], "total": 0}


def _stream_fake(*a, **k):
    GASTOS["ia_questoes"] += 1
    yield {"tipo": "fim", "total": 0}


def _refresh_fake(db, entry, url=None):
    GASTOS["download"] += 1
    return SimpleNamespace(url="https://www.planalto.gov.br/fake",
                           fetched_at=__import__("datetime").datetime.utcnow(),
                           content="Art. 1º Texto falso da lei.")


leitura_voz.ler_texto = _ler_fake
questoes_geradas.generate = _gerar_fake
questoes_geradas.generate_stream = _stream_fake
main_mod._refresh_legal = _refresh_fake
lei_seca.find_entry = lambda key: {"key": key, "title": "Lei Falsa",
                                   "url": "https://www.planalto.gov.br/fake",
                                   "marker": "Art."}
main_mod._legal_row = lambda db, key: SimpleNamespace(
    url="https://www.planalto.gov.br/fake", content="Art. 1º Texto falso da lei.")

# IA de importação ligada e contada (nunca chama de verdade)
ai_extract.available = lambda: True
ai_extract.provider = lambda: "gemini"


def _ia_import_fake(texto):
    GASTOS["ia_import"] += 1
    return {"found": 0, "with_answer": 0, "questions": []}


ai_extract.extract_from_text = _ia_import_fake
ai_extract.extract_answer_key = lambda texto: {}


def _registrar(c, email):
    r = c.post("/auth/registrar", json={"email": email, "senha": "senha-falsa-123",
                                        "nome": "Teste", "aceitou_termos": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def main():
    c = TestClient(app)
    corpo_questoes = {"articles": "1", "quantidade": 2}

    # 1) SEM token: nada pode gastar recurso.
    r = c.post("/leitura/ler", json={"texto": "Art. 1º enunciado falso"})
    assert r.status_code == 401, f"ABUSO: leitura sem login gastou áudio ({r.status_code})"
    r = c.post("/lei-seca/cf/refresh")
    assert r.status_code == 401, f"ABUSO: refresh sem login baixou a lei ({r.status_code})"
    r = c.post("/lei-seca/cf/questoes", json=corpo_questoes)
    assert r.status_code == 401, f"ABUSO: gerar questões sem login gastou IA ({r.status_code})"
    r = c.post("/lei-seca/cf/questoes/stream", json=corpo_questoes)
    assert r.status_code == 401, f"ABUSO: stream sem login gastou IA ({r.status_code})"
    assert GASTOS == {"audio": 0, "ia_questoes": 0, "download": 0, "ia_import": 0}, GASTOS

    # 2) Admin = primeira conta; aluno = segunda.
    admin = _registrar(c, "dono@exemplo.com")
    aluno = _registrar(c, "aluno@exemplo.com")

    # 3) Logado funciona; refresh só admin.
    r = c.post("/leitura/ler", json={"texto": "enunciado"}, headers=aluno)
    assert r.status_code == 200, r.text
    r = c.post("/lei-seca/cf/questoes", json=corpo_questoes, headers=aluno)
    assert r.status_code == 200, r.text
    r = c.post("/lei-seca/cf/questoes/stream", json=corpo_questoes, headers=aluno)
    assert r.status_code == 200, r.text
    r = c.post("/lei-seca/cf/refresh", headers=aluno)
    assert r.status_code == 403, f"refresh de não-admin deveria ser 403 ({r.status_code})"
    r = c.post("/lei-seca/cf/refresh", headers=admin)
    assert r.status_code == 200, r.text

    # 4) Limite por usuário: leitura 120/h, gerar questões 30/h (contando o já usado).
    for _ in range(119):
        r = c.post("/leitura/ler", json={"texto": "x"}, headers=aluno)
        assert r.status_code == 200, r.text
    r = c.post("/leitura/ler", json={"texto": "x"}, headers=aluno)
    assert r.status_code == 429, f"leitura acima do limite deveria ser 429 ({r.status_code})"
    for _ in range(28):
        r = c.post("/lei-seca/cf/questoes", json=corpo_questoes, headers=aluno)
        assert r.status_code == 200, r.text
    r = c.post("/lei-seca/cf/questoes", json=corpo_questoes, headers=aluno)
    assert r.status_code == 429, f"gerar acima do limite deveria ser 429 ({r.status_code})"
    # limite é por usuário: admin continua podendo
    r = c.post("/leitura/ler", json={"texto": "x"}, headers=admin)
    assert r.status_code == 200, r.text

    # 5) /imports: visitante importa SEM IA; logado, com IA.
    arquivo = {"file": ("prova.txt", b"texto sem questoes nem gabarito " * 20, "text/plain")}
    r = c.post("/imports?aluno=visitante-teste-1", files=arquivo)
    assert r.status_code == 200, r.text
    assert GASTOS["ia_import"] == 0, f"visitante gastou IA na importação: {GASTOS}"
    arquivo2 = {"file": ("prova2.txt", b"outro texto sem questoes nem gabarito " * 20, "text/plain")}
    r = c.post("/imports", files=arquivo2, headers=aluno)
    assert r.status_code == 200, r.text
    assert GASTOS["ia_import"] >= 1, f"logado deveria poder usar a IA: {GASTOS}"

    print("P0.2 OK: sem login não gasta, refresh só admin, limite por usuário, visitante importa sem IA")


if __name__ == "__main__":
    main()
