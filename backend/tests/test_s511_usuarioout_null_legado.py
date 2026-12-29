"""S-511: conta legada com NULL/tipo errado em campo texto do
UsuarioOut (email NULL de coluna antiga sem NOT NULL, nome/foto
nao-texto, created_at texto) derrubava login/me/preferencias com
ValidationError/AttributeError (500) — a pessoa nem entrava para
corrigir o proprio cadastro. Mesma classe do S-498 (QuestionOut),
superficie da conta que ficou de fora.

Leitura degrada so o campo sujo (vazio/sem data), sem esconder a
conta nem mexer nos campos bons.
"""
import os
import sys
import tempfile
from datetime import datetime
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s511-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/x.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main  # noqa: E402


def _usuario(**kw):
    base = dict(id=7, email="a@b.c", name="John", tema="claro",
                created_at=datetime(2026, 12, 1, 12, 0),
                foto_perfil="", termos_versao="1",
                termos_aceitos_em=None, concurso_json="")
    base.update(kw)
    return SimpleNamespace(**base)


def test_usuarioout_null_legado_nao_derruba_conta():
    sujo = main._usuario_out(_usuario(
        email=None, name=123, tema=None, foto_perfil=123,
        termos_versao=None, created_at="2026-12-01"))
    assert sujo.id == 7 and sujo.email == "" and sujo.nome == "", sujo
    assert sujo.foto == "" and sujo.termos_versao == "", sujo
    assert sujo.criado_em is None, sujo
    bom = main._usuario_out(_usuario())
    assert bom.email == "a@b.c" and bom.nome == "John", bom
    assert bom.tema == "claro" and bom.criado_em == "2026-12-01T12:00:00Z", bom


if __name__ == "__main__":
    test_usuarioout_null_legado_nao_derruba_conta()
    print("S-511 OK")
