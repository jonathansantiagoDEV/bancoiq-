"""S-333: atualizado_em invalido virava agora e sobrescrevia
destaque mais novo do servidor no sync."""
import os, sys, tempfile
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s333-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main
from app.models import Base, DestaqueTexto

def test_data_invalida_nao_sobrescreve_existente():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    dono = "user:333"
    db.add(DestaqueTexto(owner_id=dono, client_id="c1", grupo="c1",
        scope="lei:cf88", rotulo="CF", inicio=0, fim=10, cor="amarelo",
        texto="texto novo do servidor", tipo="destaque",
        atualizado_em=datetime.utcnow() - timedelta(days=1)))
    db.commit()
    item = main._DestaqueIn(client_id="c1", scope="lei:cf88", inicio=0, fim=10,
        texto="texto velho com data quebrada", atualizado_em="nao-e-data")
    out = main.sincronizar_destaques(
        main._DestaquesSyncIn(itens=[item]), request=None, aluno=dono, db=db)
    linha = db.query(DestaqueTexto).filter_by(owner_id=dono, client_id="c1").one()
    assert linha.texto == "texto novo do servidor", (out, linha.texto)
