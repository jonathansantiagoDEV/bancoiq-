"""S-583: mapa legado com campo fora de tipo (tamanho em texto
"abc"/"1234", titulo/nome BLOB de coluna antiga sem tipo forte)
derrubava a listagem inteira no MapaOut (ValidationError), igual
ao QuestionOut do S-498 e ao UsuarioOut do S-511 — o mapa ficou.

Leitura degrada so o campo sujo: texto nao-texto vale vazio,
tamanho em texto numerico vale como numero e lixo vale 0, sem
esconder o mapa nem mexer nos campos bons.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s583-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.schemas import MapaOut  # noqa: E402


def _mapa(**kw):
    base = dict(id=1, titulo="Mapa", disciplina="Constitucional",
                nome_original="mapa.png", content_type="image/png",
                tamanho=1234, criado_em="2026-12-29T12:00:00Z",
                duplicado=False, message="")
    base.update(kw)
    return SimpleNamespace(**base)


def test_mapaout_legado_nao_derruba_lista():
    sujo = _mapa(titulo=b"\xff\xfe", disciplina=None,
                 nome_original=b"\xff", content_type=None,
                 tamanho="abc", criado_em=None, message=b"\xff")
    numerico = _mapa(id=2, tamanho="1234")
    bom = _mapa(id=3)
    # main._mapa_out constroi por kwargs, campo a campo
    out = [MapaOut(**vars(m)) for m in (sujo, numerico, bom)]
    json.dumps([o.model_dump() for o in out], allow_nan=False)
    assert out[0].titulo == "" and out[0].disciplina == "", out[0]
    assert out[0].nome_original == "" and out[0].content_type == "", out[0]
    assert out[0].tamanho == 0 and out[0].criado_em == "", out[0]
    assert out[0].message == "", out[0]
    assert out[1].tamanho == 1234, out[1]
    assert out[2].titulo == "Mapa" and out[2].tamanho == 1234, out[2]


if __name__ == "__main__":
    test_mapaout_legado_nao_derruba_lista()
    print("S-583 OK")
