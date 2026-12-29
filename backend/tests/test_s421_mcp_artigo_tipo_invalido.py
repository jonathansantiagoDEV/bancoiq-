"""S-421: MCP lei_seca_ler com artigo bool era ignorado e devolvia
a lei inteira em silencio, em vez de erro (residual do S-414, que
tratou float quebrado; bool e subclasse de int, classe S-215, e
caia no texto vazio). Lista/dict seguem o S-213 (vale vazio)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SEED_ACERVO", "false")
os.environ.setdefault("BANCOIQ_BOOT_SYNC", "1")
os.environ.setdefault("BANCOIQ_KEEPALIVE", "0")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import mcp_connector  # noqa: E402
from app.models import Base, LegalText, User  # noqa: E402


def _ler(artigo):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    u = User(email="a@e.com", name="A", password_hash="x")
    db.add(u)
    db.add(LegalText(owner_id="local-dev", key="l9784", url="https://x",
                     content=("Art. 5 texto do quinto.\n"
                              "Art. 6 texto do sexto.")))
    db.commit()
    return mcp_connector._ferramenta_lei_ler(
        db, u, {"chave": "l9784", "artigo": artigo})["texto"]


def test_artigo_tipo_invalido_erro():
    for invalido in (True, False):
        try:
            texto = _ler(invalido)
        except ValueError:
            continue
        raise AssertionError(
            f"artigo {invalido!r} aceito em silencio: {texto!r}")


def test_artigo_valido_inalterado():
    for valido in (5, "5", 5.0):
        texto = _ler(valido)
        assert "quinto" in texto and "sexto" not in texto, texto
    # sem artigo: lei inteira continua sendo o contrato
    assert "sexto" in _ler(None)
    assert "sexto" in _ler("")
    # lista/dict: contrato S-213 (nao-texto vale vazio), inalterado
    assert "sexto" in _ler(["5"])


if __name__ == "__main__":
    test_artigo_tipo_invalido_erro()
    test_artigo_valido_inalterado()
    print("S-421 OK")
