"""S-473: destaque com atualizado_em extremo com fuso
("0001-01-01T00:00:00+14:00" / "9999-12-31T23:59:59-14:00")
derrubava o PUT /destaques/sincronizar inteiro com OverflowError.

A conversao para UTC estoura a faixa do datetime (ano 0 / ano
10000) e o except so cobria ValueError: um item corrompido no
aparelho fazia o lote todo responder 500 a cada sync, para
sempre. Data extrema vale data quebrada (regra do S-333):
existente fica, novo entra com agora, resto do lote segue.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s473-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, DestaqueTexto  # noqa: E402


def _item(client_id, atualizado_em, texto="grifo"):
    return main._DestaqueIn(client_id=client_id, scope="lei:cf88",
                            inicio=0, fim=5, texto=texto,
                            atualizado_em=atualizado_em)


def test_data_extrema_com_fuso_nao_derruba_lote():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    dono = "user:473"
    out = main.sincronizar_destaques(
        main._DestaquesSyncIn(itens=[
            _item("c-min", "0001-01-01T00:00:00+14:00"),
            _item("c-max", "9999-12-31T23:59:59-14:00"),
            _item("c-bom", "2026-12-29T12:00:00Z"),
        ]), request=None, aluno=dono, db=db)
    assert out["salvos"] == 3, out
    ids = {d.client_id for d in
           db.query(DestaqueTexto).filter_by(owner_id=dono).all()}
    assert ids == {"c-min", "c-max", "c-bom"}, ids


def test_data_extrema_nao_sobrescreve_existente():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    dono = "user:473"
    main.sincronizar_destaques(
        main._DestaquesSyncIn(itens=[
            _item("c1", "2026-12-29T12:00:00Z", texto="versao boa")]),
        request=None, aluno=dono, db=db)
    out = main.sincronizar_destaques(
        main._DestaquesSyncIn(itens=[
            _item("c1", "9999-12-31T23:59:59-14:00", texto="corrompida")]),
        request=None, aluno=dono, db=db)
    linha = db.query(DestaqueTexto).filter_by(owner_id=dono).one()
    assert linha.texto == "versao boa", (out, linha.texto)


if __name__ == "__main__":
    test_data_extrema_com_fuso_nao_derruba_lote()
    test_data_extrema_nao_sobrescreve_existente()
    print("S-473 OK")
