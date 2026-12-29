"""S-449: DestaqueTexto.atualizado_em aware (Postgres
timestamptz, classe S-387/S-428/S-431) no min() do sync de
destaques derrubava o PUT /destaques/sincronizar com TypeError
(500) sempre que o destaque ja existia no servidor.

Aware normaliza para UTC ingenuo (conversao de verdade):
destaque do servidor mais novo em -03:00 nao regride para item
mais velho do aparelho.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s449-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, DestaqueTexto  # noqa: E402


def test_atualizado_aware_nao_derruba_sync_nem_regride():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    dono = "user:449"
    db.add(DestaqueTexto(
        owner_id=dono, client_id="c1", grupo="c1", scope="lei:cf88",
        rotulo="CF", inicio=0, fim=10, cor="amarelo",
        texto="texto novo do servidor", tipo="destaque",
        atualizado_em=datetime.utcnow()))
    db.commit()
    linha = db.query(DestaqueTexto).filter_by(owner_id=dono).one()
    # servidor: agora+2h UTC, grafado em -03:00 (parede = agora-1h;
    # apagar o fuso sem converter faria o item velho vencer)
    fuso = timezone(timedelta(hours=-3))
    linha.atualizado_em = (
        datetime.now(timezone.utc) + timedelta(hours=2)).astimezone(fuso)
    item = main._DestaqueIn(
        client_id="c1", scope="lei:cf88", inicio=0, fim=10,
        texto="texto velho do aparelho",
        atualizado_em=datetime.utcnow().isoformat() + "Z")
    out = main.sincronizar_destaques(
        main._DestaquesSyncIn(itens=[item]), request=None,
        aluno=dono, db=db)
    assert linha.texto == "texto novo do servidor", (out, linha.texto)


if __name__ == "__main__":
    test_atualizado_aware_nao_derruba_sync_nem_regride()
    print("S-449 OK")
