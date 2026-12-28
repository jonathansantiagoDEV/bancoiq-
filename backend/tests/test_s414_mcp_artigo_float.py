"""S-414: MCP lei_seca_ler com artigo=5.0 (float inteiro, comum em
cliente JSON) era ignorado e devolvia a lei inteira; 5.5 idem em
vez de erro."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import Base, LegalText, User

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

def test_float_inteiro_vira_artigo():
    texto = _ler(5.0)
    assert "quinto" in texto and "sexto" not in texto, texto

def test_float_quebrado_erro():
    try:
        _ler(5.5)
    except ValueError:
        return
    raise AssertionError("artigo 5.5 aceito em silencio")

if __name__ == "__main__":
    test_float_inteiro_vira_artigo(); test_float_quebrado_erro()
    print("S-414 OK")
