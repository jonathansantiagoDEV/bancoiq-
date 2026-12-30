"""S-581: tarefa/resposta de agente com campo texto legado fora
de tipo (BLOB/NULL de coluna antiga sem tipo forte) saia crua em
_task_out/historico e o BLOB derrubava o JSON de listar/detalhe
(TypeError: bytes is not JSON serializable). S-509 normalizou
attempts/schema_version — os textos ficaram.

Nao-texto vale vazio so naquele campo (padrao S-510/S-547), sem
apagar tarefa nem historico; texto bom segue igual.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s581-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import agents  # noqa: E402


def _tarefa(**kw):
    base = dict(id=1, sender="mengao", idempotency_key="k581",
                type="bug", title="Titulo", body="Corpo",
                priority="high", status="pending", claimed_by="",
                attempts=1, schema_version=1, request_id="r581",
                lease_expires_at=None, created_at=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_task_out_blob_degrada_so_o_campo():
    suja = _tarefa(sender=b"mengao", idempotency_key=b"k",
                   type=b"bug", title=b"T", body=b"B",
                   priority=b"high", status=b"pending",
                   claimed_by=b"spider", request_id=b"r")
    out = agents._task_out(suja)
    json.dumps(out, allow_nan=False)
    for campo in ("sender", "idempotency_key", "type", "title",
                  "body", "priority", "status", "claimed_by",
                  "request_id"):
        assert out[campo] == "", (campo, out)
    assert out["attempts"] == 1 and out["schema_version"] == 1, out
    nula = agents._task_out(_tarefa(title=None, body=None,
                                    request_id=None))
    assert nula["title"] == "" and nula["body"] == "", nula
    boa = agents._task_out(_tarefa())
    assert boa["sender"] == "mengao" and boa["title"] == "Titulo", boa
    assert boa["status"] == "pending" and boa["request_id"] == "r581", boa


if __name__ == "__main__":
    test_task_out_blob_degrada_so_o_campo()
    print("S-581 OK")
