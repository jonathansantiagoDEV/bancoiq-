"""S-461: CronogramaProgresso.datas com JSON de tipo errado derrubava
GET e PUT /cronograma para sempre.

O try so cobria o json.loads: datas='[1, "2026-12-01"]' (lista mista
legada) estourava TypeError no sorted() da leitura e no
sorted(atuais | novas) da escrita; datas='"2026-12-01"' (texto) saia
fatiado caractere a caractere e datas='{"2026-12-01": true}' saia
como lista de chaves. So data real (AAAA-MM-DD valida, mesma regra
do PUT) sobrevive; o resto degrada sem apagar as datas boas.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s461-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, CronogramaProgresso, User  # noqa: E402
from app.schemas import CronogramaIn  # noqa: E402


def _db(datas):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    user = User(email="aluno@exemplo.com", password_hash="x")
    db.add(user)
    db.commit()
    db.add(CronogramaProgresso(owner_id=f"user:{user.id}", datas=datas))
    db.commit()
    return db, user


def test_leitura_lista_mista_mantem_so_data_real():
    db, user = _db('[1, "2026-12-01", null, "lixo", "2026-02-31"]')
    out = main.cronograma_ler(user=user, db=db)
    assert out["datas"] == ["2026-12-01"], out


def test_leitura_texto_e_objeto_nao_fatiam():
    for datas in ('"2026-12-01"', '{"2026-12-01": true}', "42"):
        db, user = _db(datas)
        out = main.cronograma_ler(user=user, db=db)
        assert out["datas"] == [], (datas, out)


def test_escrita_sobre_lista_mista_nao_derruba_e_preserva_boa():
    db, user = _db('[1, "2026-12-01"]')
    out = main.cronograma_salvar(
        CronogramaIn(datas=["2026-12-02"]), user=user, db=db)
    assert out["datas"] == ["2026-12-01", "2026-12-02"], out


if __name__ == "__main__":
    test_leitura_lista_mista_mantem_so_data_real()
    test_leitura_texto_e_objeto_nao_fatiam()
    test_escrita_sobre_lista_mista_nao_derruba_e_preserva_boa()
    print("S-461 OK")
