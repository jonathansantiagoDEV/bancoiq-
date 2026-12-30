"""S-607: exportacao LGPD com 1e999 legado nos campos JSON
(concurso_json/valor_json) virava Infinity pelo parse_float do
json.loads — o S-508 saneou so as constantes NaN/Infinity
(parse_constant) — e saia cru no arquivo "meus-dados": JSON
invalido que nenhum JSON.parse abre (classe S-594, que corrigiu
a composicao do simulado e nao a exportacao).

Nao-finito aninhado vale null so naquele valor; o resto do
campo e da exportacao segue intacto, sem apagar linha.
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s607-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from app import lgpd  # noqa: E402
from app.models import Base, EstadoConta, User  # noqa: E402


def _db():
    engine = create_engine("sqlite://", connect_args={
        "check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add(User(id=7, email="a@b.c", name="John", password_hash="x",
                concurso_json='{"nome": "X", "horasDia": 1e999}'))
    db.add(EstadoConta(
        owner_id="user:7", chave="bancoiq_x",
        valor_json='{"nota": 1e999, "lista": [-1e999, 9.5]}',
        atualizado_em_ms=1000))
    db.commit()
    return db


def test_exportacao_lgpd_1e999_json_valido():
    db = _db()
    resp = lgpd.exportar_meus_dados(user=db.get(User, 7), db=db)

    async def _corpo():
        partes = []
        async for pedaco in resp.body_iterator:
            partes.append(pedaco if isinstance(pedaco, str)
                          else pedaco.decode("utf-8"))
        return "".join(partes)

    bruto = asyncio.run(_corpo())
    # JSON de verdade: nao-finito cru recusa na leitura
    dados = json.loads(
        bruto,
        parse_constant=lambda c: (_ for _ in ()).throw(
            AssertionError(f"constante crua na exportacao: {c}")))
    assert dados["conta"]["concurso_json"] == {
        "nome": "X", "horasDia": None}, dados["conta"]
    estado = dados["dados"]["estado_conta"][0]["valor_json"]
    assert estado == {"nota": None, "lista": [None, 9.5]}, estado


if __name__ == "__main__":
    test_exportacao_lgpd_1e999_json_valido()
    print("S-607 OK")
