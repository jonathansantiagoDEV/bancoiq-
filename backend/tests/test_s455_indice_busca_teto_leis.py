"""S-455: teto de 8.000 do indice de busca vazava dentro de uma lei.

indice_busca so conferia o teto DEPOIS de indexar todos os
paragrafos da lei: uma lei com 8.100 paragrafos entrava inteira
(e os titulos das entradas seguintes ainda somavam), entao o
payload do pre-carregamento passava do teto que o proprio codigo
declara. O corte tem de valer no meio do laco de paragrafos.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s455-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ.setdefault("SEED_ACERVO", "false")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, LegalText  # noqa: E402
from app.services import cockpit  # noqa: E402

CF = "\n".join(f"Art. {i}. paragrafo constitucional marcador455 {i}"
               for i in range(1, 8101))


def test_indice_respeita_teto_de_8000_leis():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(LegalText(owner_id=cockpit.OWNER_ACERVO, key="cf88", content=CF))
    db.commit()
    cockpit._INDICE_CACHE.clear()
    dados = cockpit.indice_busca(db, "aluno:s455")
    assert len(dados["leis"]) <= 8000, len(dados["leis"])
    assert dados["leis_truncadas"] is True, dados["leis_truncadas"]


if __name__ == "__main__":
    test_indice_respeita_teto_de_8000_leis()
    print("S-455 OK")
