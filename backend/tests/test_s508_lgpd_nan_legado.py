"""S-508: exportacao LGPD com NaN/Infinity legado nos campos JSON
(concurso_json/valor_json/estado_json, gravados antes do S-153
barrar na escrita) saia com as constantes cruas: arquivo
"meus-dados" era JSON invalido que nenhum JSON.parse abre, e a
exportacao da conta quebrava para sempre (classe S-496/S-499,
superficie LGPD que ficou de fora).

Leitura sanea so a constante suja (vira null), sem apagar linha
nem os campos bons.
"""
import asyncio
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s508-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/x.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import lgpd  # noqa: E402
from app.models import (Base, CronometroEstado, EstadoConta,  # noqa: E402
                        User)


def _db():
    engine = create_engine("sqlite://", connect_args={
        "check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add(User(id=7, email="a@b.c", name="John", password_hash="x",
                concurso_json='{"nome": "X", "horasDia": NaN}'))
    db.add(EstadoConta(owner_id="user:7", chave="bancoiq_x",
                       valor_json='{"nota": Infinity, "boa": 9.5}',
                       atualizado_em_ms=1000))
    db.add(CronometroEstado(owner_id="user:7",
                            estado_json='{"v": 1, "restante": -Infinity}',
                            atualizado_em_ms=1000))
    db.commit()
    return db


def test_exportacao_lgpd_nan_legado_json_valido():
    db = _db()
    resp = lgpd.exportar_meus_dados(user=db.get(User, 7), db=db)

    async def _corpo():
        partes = []
        async for pedaco in resp.body_iterator:
            partes.append(pedaco if isinstance(pedaco, str)
                          else pedaco.decode("utf-8"))
        return "".join(partes)

    bruto = asyncio.run(_corpo())
    # JSON de verdade: constante crua recusa na leitura
    dados = json.loads(
        bruto,
        parse_constant=lambda c: (_ for _ in ()).throw(
            AssertionError(f"constante crua na exportacao: {c}")))
    assert dados["conta"]["concurso_json"] == {
        "nome": "X", "horasDia": None}, dados["conta"]
    estado = dados["dados"]["estado_conta"][0]["valor_json"]
    assert estado == {"nota": None, "boa": 9.5}, estado
    crono = dados["dados"]["cronometro_estado"][0]["estado_json"]
    assert crono == {"v": 1, "restante": None}, crono


if __name__ == "__main__":
    test_exportacao_lgpd_nan_legado_json_valido()
    print("S-508 OK")
