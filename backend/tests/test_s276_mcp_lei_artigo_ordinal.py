import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import Base, LegalText, User
def _db(content):
    e=create_engine("sqlite://"); Base.metadata.create_all(e)
    db=sessionmaker(bind=e)()
    u=User(email="t@e.com",name="T",password_hash="x"); db.add(u)
    db.add(LegalText(owner_id="local-dev",key="l9784",url="https://x",content=content))
    db.commit(); return db,u
def test_artigo_ordinal_encontra():
    db,u=_db("Art. 5\u00ba texto do quinto.\nArt. 6\u00ba texto do sexto.")
    out=mcp_connector._ferramenta_lei_ler(db,u,{"chave":"l9784","artigo":"5"})
    assert "texto do quinto" in out["texto"] and "sexto" not in out["texto"]
def test_vizinho_sufixo_nao_substitui():
    db,u=_db("Art. 5-A texto do cinco-a.\nArt. 6 texto do sexto.")
    try:
        mcp_connector._ferramenta_lei_ler(db,u,{"chave":"l9784","artigo":"5"})
        raise AssertionError("devia nao encontrar")
    except ValueError:
        pass
    out=mcp_connector._ferramenta_lei_ler(db,u,{"chave":"l9784","artigo":"5-A"})
    assert "cinco-a" in out["texto"]
