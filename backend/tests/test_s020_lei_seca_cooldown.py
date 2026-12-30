"""S-020: GET publico da lei seca forcava download sem freio.

GET /lei-seca/{key} nao pede login e, com a copia vencida/ausente,
chamava _refresh_legal a cada pedido: fetch de ate 20s por fonte
reserva, sem cooldown nem single-flight. Com a fonte oficial fora
do ar, cada visitante repetia o download que acabou de falhar,
prendendo thread e martelando o site oficial. Correcao: refresh
AUTOMATICO (GET e gerar questoes) com cooldown por norma (5 min
entre tentativas, registrado antes de baixar); refresh manual do
dono (POST /refresh e PUT) continua direto, sem cooldown.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s020-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LegalText  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
_cab_cache = {}
def _cab_principal():
    if "h" not in _cab_cache:
        r = client.post("/auth/registrar", json={"email": "principal@s020.test", "senha": "senha-forte-123", "nome": "Principal"})
        _cab_cache["h"] = {"Authorization": f"Bearer {r.json()['token']}"}
    return _cab_cache["h"]
_chamadas = {"n": 0}


def _fetch_falha(url, marker="", key=""):
    _chamadas["n"] += 1
    raise ValueError("fonte oficial fora do ar (teste)")


def _preparar():
    main.lei_seca.fetch_law_text = _fetch_falha
    _chamadas["n"] = 0
    if hasattr(main, "_refresh_automatico_em"):
        main._refresh_automatico_em.clear()
    db = SessionLocal()
    db.query(LegalText).delete()
    db.commit()
    db.close()


def test_get_sem_copia_nao_repete_download_que_falhou():
    _preparar()
    r1 = client.get("/lei-seca/lai", headers=_cab_principal())
    assert r1.status_code == 502, (r1.status_code, r1.text)
    r2 = client.get("/lei-seca/lai", headers=_cab_principal())
    assert r2.status_code == 502, (r2.status_code, r2.text)
    assert _chamadas["n"] == 1, _chamadas  # 2o GET nao baixou de novo


def test_get_com_copia_vencida_serve_cache_sem_remartelar():
    _preparar()
    db = SessionLocal()
    db.add(LegalText(
        owner_id=main.OWNER, key="lai", url="https://www.planalto.gov.br/x",
        content=("Art. 1 Texto guardado da lei de acesso a informacao.\n"
                 "Art. 47 Texto final guardado, copia completa anterior."),
        fetched_at=datetime.utcnow() - timedelta(days=30), last_error=""))
    db.commit()
    db.close()
    for _ in range(3):
        r = client.get("/lei-seca/lai", headers=_cab_principal())
        assert r.status_code == 200, (r.status_code, r.text)
        assert "copia completa anterior" in r.json()["text"]
    assert _chamadas["n"] == 1, _chamadas


def test_refresh_manual_do_dono_nao_tem_cooldown():
    # _refresh_legal e o caminho manual (POST /refresh e PUT, so admin):
    # continua tentando na hora, mesmo apos falha automatica recente.
    _preparar()
    r = client.get("/lei-seca/lai", headers=_cab_principal())
    assert r.status_code == 502 and _chamadas["n"] == 1
    entry = main.lei_seca.find_entry("lai")
    db = SessionLocal()
    try:
        main._refresh_legal(db, entry)
        raise AssertionError("fetch falho devia levantar")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 502, exc
    finally:
        db.close()
    assert _chamadas["n"] == 2, _chamadas


if __name__ == "__main__":
    test_get_sem_copia_nao_repete_download_que_falhou()
    test_get_com_copia_vencida_serve_cache_sem_remartelar()
    test_refresh_manual_do_dono_nao_tem_cooldown()
    print("test_s020 ok")
