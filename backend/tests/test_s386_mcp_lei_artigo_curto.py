"""S-386: MCP lei, artigo curto vazava o artigo seguinte.

O corte do proximo artigo procurava em resto[10:] (pressupondo
cabecalho+corpo com mais de 10 caracteres): "Art. 1 X\\nArt. 2 ..."
tinha o "\\nArt. 2" comecando antes do offset 10, o ^ nao casava
e a resposta trazia o art. 1 E o art. 2 inteiro. Artigo pedido
nao pode casar vizinho por prefixo (S-276) nem vazar o seguinte.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import Base, LegalText, User  # noqa: E402


def _ler(content, artigo):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    u = User(email="a@e.com", name="A", password_hash="x")
    db.add(u)
    db.add(LegalText(owner_id="local-dev", key="l9784",
                     url="https://x", content=content))
    db.commit()
    return mcp_connector._ferramenta_lei_ler(
        db, u, {"chave": "l9784", "artigo": artigo})["texto"]


def test_artigo_curto_nao_vaza_seguinte():
    texto = _ler("Art. 1 X\nArt. 2 texto do segundo artigo.\n"
                 "Art. 3 texto do terceiro.", "1")
    assert "Art. 1" in texto and "segundo" not in texto, texto
    texto = _ler("Art. 1º X\nArt. 2º texto do segundo.", "1")
    assert "segundo" not in texto, texto


def test_prefixo_e_sufixo_continuam_exatos():
    content = ("Art. 5 texto do quinto.\nArt. 5-A texto do cinco-a.\n"
               "Art. 50 texto do cinquenta.\nArt. 6 texto do sexto.")
    assert "cinco-a" not in _ler(content, "5")
    assert "cinquenta" not in _ler(content, "5")
    assert "cinco-a" in _ler(content, "5-A")
    assert "cinquenta" in _ler(content, "50")


if __name__ == "__main__":
    test_artigo_curto_nao_vaza_seguinte()
    test_prefixo_e_sufixo_continuam_exatos()
    print("S-386 OK")
