"""S-485: surrogate solto (JSON "\\ud800") no valor do estado /
cronometro / concurso passava no schema e derrubava a escrita com
500 (Postgres recusa o encode; a resposta nem serializa em UTF-8).

Mesma classe do S-153 (NaN/Infinity): texto que nao e JSON/UTF-8
valido recusa na validacao (422), sem derrubar a sincronia inteira
com 500. Emoji e acento legitimos seguem passando.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s485-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from pydantic import ValidationError  # noqa: E402
from app.schemas import CronometroIn, EstadoItemIn, PreferenciasIn  # noqa: E402

SURROGATE = "\ud800"


def _recusa(fn):
    try:
        fn()
    except ValidationError:
        return
    raise AssertionError("surrogate solto nao pode passar na validacao")


def test_valor_estado_surrogate_recusado():
    _recusa(lambda: EstadoItemIn(valor=SURROGATE))
    _recusa(lambda: EstadoItemIn(valor={"chave": ["ok", SURROGATE]}))
    _recusa(lambda: EstadoItemIn(valor={SURROGATE: 1}))


def test_cronometro_e_concurso_surrogate_recusados():
    _recusa(lambda: CronometroIn(estado={"v": 1, "x": SURROGATE}))
    _recusa(lambda: PreferenciasIn(concurso={"nome": SURROGATE}))


def test_texto_legitimo_segue_passando():
    item = EstadoItemIn(valor={"nome": "João 🎓", "nota": "ação"})
    assert item.valor["nome"] == "João 🎓", item


if __name__ == "__main__":
    test_valor_estado_surrogate_recusado()
    test_cronometro_e_concurso_surrogate_recusados()
    test_texto_legitimo_segue_passando()
    print("S-485 OK")
