"""S-137: faixa dos ids de caminho e do preview de importacao.

Os ids de caminho (file_id, mapa_id, item_id, sessao_id,
simulado_id, question_id, task_id) iam direto para a query
(filter_by(id=...) / db.get): inteiro acima do bigint do Postgres
estoura na comparacao e vira 500 em vez do 404 amigavel — mesma
classe do S-134 (AttemptIn.question_id). A ordem do simulado e
int4. No preview, start/chars sem faixa: chars negativo estoura
no substring do Postgres e start gigante passa do int4.

O pacote parcial nao importa app.main inteiro; o teste confere as
anotacoes/defaults via AST e valida a faixa com um modelo
pydantic equivalente ao Annotated usado nas rotas.
"""
import ast
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
BIGINT_MAX = 9223372036854775807
INT32_MAX = 2147483647

ROTAS_ID = {
    "delete_import": "file_id",
    "delete_unanswered": "file_id",
    "reparse": "file_id",
    "preview": "file_id",
    "arquivo_mapa": "mapa_id",
    "excluir_mapa": "mapa_id",
    "concluir_item_revisao": "item_id",
    "encerrar_sessao_estudo": "sessao_id",
    "obter_simulado": "simulado_id",
    "responder_simulado": "simulado_id",
    "entregar_simulado": "simulado_id",
    "abandonar_simulado": "simulado_id",
    "marcar_gabarito": "question_id",
    "legal_spider_status": "task_id",
}


def _funcoes():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    return {no.name: no for no in arvore.body
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _anotacao(fn, nome):
    for arg in fn.args.args:
        if arg.arg == nome:
            return ast.unparse(arg.annotation) if arg.annotation else ""
    raise AssertionError(f"{fn.name} sem parametro {nome}")


def _default(fn, nome):
    args = fn.args.args
    defaults = fn.args.defaults
    pares = dict(zip([a.arg for a in args[len(args) - len(defaults):]],
                     defaults))
    return ast.unparse(pares[nome]) if nome in pares else ""


def test_ids_de_caminho_com_faixa_bigint():
    funcoes = _funcoes()
    fonte = MAIN.read_text(encoding="utf-8")
    assert "_IdPath = Annotated[int, _FPath(ge=1, le=9223372036854775807)]" \
        in fonte
    for rota, param in ROTAS_ID.items():
        assert _anotacao(funcoes[rota], param) == "_IdPath", rota
    assert "_FPath(ge=1, le=2147483647)" in _anotacao(
        funcoes["responder_simulado"], "ordem")


def test_preview_start_chars_com_faixa():
    preview = _funcoes()["preview"]
    assert _default(preview, "start") == "Query(0, ge=0, le=2147483646)"
    assert _default(preview, "chars") == "Query(3000, ge=0, le=20000)"


class _Faixa(BaseModel):
    id: int = Field(ge=1, le=BIGINT_MAX)


def test_faixa_recusa_gigante_e_aceita_legitimo():
    for ruim in (BIGINT_MAX + 1, 10 ** 30, 0, -1):
        try:
            _Faixa(id=ruim)
        except ValidationError:
            continue
        raise AssertionError(f"id {ruim} deveria ser recusado")
    assert _Faixa(id=1).id == 1
    assert _Faixa(id=BIGINT_MAX).id == BIGINT_MAX
    assert INT32_MAX < BIGINT_MAX
