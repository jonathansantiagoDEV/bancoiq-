"""S-619: JSON legado com numero nao-finito fora da exportacao
LGPD (S-607) seguia cru: _json_legado do main so saneava as
constantes NaN/Infinity (parse_constant, S-496/S-499) e 1e999
gravado em estado_json/valor_json virava Infinity pelo
parse_float, saindo cru em /estado e /cronometro; e o
concurso_json era lido sem saneamento nenhum no main
(_concurso_da_conta, sai no UsuarioOut do login) e no MCP
(_concurso, ferramenta edital) — NaN/1e999 dentro do objeto
saiam crus e o JSON.parse do navegador/IA recusava a resposta
inteira (classe S-594/S-607).

Nao-finito aninhado vale null so naquele valor; o resto do
campo segue intacto, sem apagar linha nem esconder o concurso.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s619-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main, mcp_connector  # noqa: E402


def _json_valido(dados):
    # allow_nan=False: nao-finito cru estoura aqui, como no
    # JSON.parse do navegador
    return json.loads(json.dumps(dados, allow_nan=False))


def test_json_legado_1e999_e_constantes():
    valor = main._json_legado(
        '{"nota": 1e999, "lista": [-1e999, NaN, Infinity, 9.5],'
        ' "nome": "x"}')
    assert _json_valido(valor) == {
        "nota": None, "lista": [None, None, None, 9.5],
        "nome": "x"}, valor
    assert main._json_legado('{"ok": 2.5}') == {"ok": 2.5}
    assert main._json_legado("lixo") is None


def test_concurso_legado_nao_finito_main_e_mcp():
    bruto = ('{"nome": "DPE-PB", "horasDia": 1e999,'
             ' "meta": NaN, "materias": ["Portugues"]}')
    usuario = SimpleNamespace(concurso_json=bruto)
    for leitor in (main._concurso_da_conta, mcp_connector._concurso):
        concurso = leitor(usuario)
        assert _json_valido(concurso) == {
            "nome": "DPE-PB", "horasDia": None, "meta": None,
            "materias": ["Portugues"]}, (leitor, concurso)
    bom = SimpleNamespace(
        concurso_json='{"nome": "X", "horasDia": 3}')
    assert main._concurso_da_conta(bom) == {"nome": "X", "horasDia": 3}
    assert mcp_connector._concurso(bom) == {"nome": "X", "horasDia": 3}
    assert main._concurso_da_conta(
        SimpleNamespace(concurso_json="lixo")) is None
    assert mcp_connector._concurso(
        SimpleNamespace(concurso_json="")) is None


if __name__ == "__main__":
    test_json_legado_1e999_e_constantes()
    test_concurso_legado_nao_finito_main_e_mcp()
    print("S-619 OK")
