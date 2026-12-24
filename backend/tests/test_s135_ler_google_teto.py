"""S-135: tetos em _LerIn.texto e _SupabaseGoogleIn.access_token.

_LerIn.texto nao tinha teto: o servico de voz roda regex sobre o
texto inteiro e so depois corta em MAX_CHARS=6000, entao texto
gigante (ate o teto de corpo) era varrido inteiro a cada pedido.
_SupabaseGoogleIn.access_token tambem nao: token gigante ia inteiro
no header Authorization da chamada externa ao Supabase (JWT real
tem ~1-2 mil caracteres). Tetos generosos acima do uso real.

As classes vivem em app/main.py (importar o modulo inteiro puxa o
app); o teste extrai so as definicoes via AST e executa com o
namespace pydantic, provando a validacao do schema.
"""
import ast
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def _classes():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    ns = {"_BaseModel": BaseModel, "_Field": Field}
    for no in arvore.body:
        if isinstance(no, ast.ClassDef) and no.name in (
                "_LerIn", "_SupabaseGoogleIn"):
            exec(compile(ast.Module(body=[no], type_ignores=[]),
                         str(MAIN), "exec"), ns)
    return ns["_LerIn"], ns["_SupabaseGoogleIn"]


_LerIn, _SupabaseGoogleIn = _classes()


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_gigante_recusado():
    assert _recusado(lambda: _LerIn(texto="a" * 20001))
    assert _recusado(lambda: _LerIn(texto="a" * 500000))
    assert _recusado(lambda: _SupabaseGoogleIn(access_token="a" * 8193))
    assert _recusado(lambda: _SupabaseGoogleIn(access_token="a" * 500000))


def test_legitimo_passa():
    # Questao + alternativas + comentario cabem folgados; o servico
    # usa no maximo 6000 caracteres falaveis.
    assert len(_LerIn(texto="a" * 6000).texto) == 6000
    assert _LerIn(texto="Questao de exemplo.").texto
    assert len(_SupabaseGoogleIn(access_token="a" * 2000).access_token) == 2000
    assert _SupabaseGoogleIn(access_token="jwt.curto").senha_atual == ""
