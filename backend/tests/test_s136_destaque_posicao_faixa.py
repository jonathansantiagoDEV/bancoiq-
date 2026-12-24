"""S-136: posicao de destaque fora do Integer nao derruba o sync.

DestaqueTexto.inicio/fim sao Integer (int4 no Postgres). O handler
de sincronizar_destaques so recusava inicio negativo e fim <=
inicio: um item com fim acima de 2.147.483.647 passava, estourava
no commit e derrubava o lote inteiro (500), inclusive os destaques
validos do mesmo envio. A correcao pula o item invalido no handler
(mesmo destino dos demais invalidos), sem 422 no lote todo.

O pacote parcial nao importa app.main inteiro; o teste extrai a
funcao do handler via AST e a executa com banco falso, provando o
comportamento (item gigante pulado, validos salvos).
"""
import ast
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
INT32_MAX = 2147483647


class _HTTPException(Exception):
    def __init__(self, status_code, detail=""):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class _DestaqueTexto:
    id = "id"
    owner_id = "owner_id"
    client_id = "client_id"

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class _Query:
    def __init__(self, db, alvo):
        self.db = db
        self.alvo = alvo

    def filter(self, *args, **kwargs):
        return self

    def filter_by(self, **kwargs):
        return self

    def scalar(self):
        return 0

    def first(self):
        return None

    def delete(self, synchronize_session=False):
        return 0


class _DB:
    def __init__(self):
        self.adicionados = []
        self.commits = 0

    def query(self, alvo):
        return _Query(self, alvo)

    def add(self, item):
        self.adicionados.append(item)

    def commit(self):
        self.commits += 1


def _handler():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    for no in arvore.body:
        if isinstance(no, ast.FunctionDef) and no.name == "sincronizar_destaques":
            no.decorator_list = []
            no.returns = None
            for arg in no.args.args:
                arg.annotation = None
            no.args.defaults = [ast.Constant(value=None)] * len(no.args.defaults)
            ns = {
                "HTTPException": _HTTPException,
                "DestaqueTexto": _DestaqueTexto,
                "func": SimpleNamespace(count=lambda campo: campo),
                "datetime": datetime,
                "timedelta": timedelta,
                "_MAX_DESTAQUES_DONO": 5000,
                "_CORES_DESTAQUE": {"amarelo"},
                "_TIPOS_ANOTACAO": {"destaque"},
                "_limitar_uso_dono": lambda dono, recurso: None,
                "_ip_real": lambda request: "127.0.0.1",
            }
            modulo = ast.fix_missing_locations(
                ast.Module(body=[no], type_ignores=[]))
            exec(compile(modulo, str(MAIN), "exec"), ns)
            return ns["sincronizar_destaques"]
    raise AssertionError("sincronizar_destaques nao encontrado")


def _item(client_id, inicio, fim):
    return SimpleNamespace(
        client_id=client_id, grupo="", scope="lei:cf:1", rotulo="",
        inicio=inicio, fim=fim, cor="amarelo", texto="trecho",
        contexto_antes="", contexto_depois="", nota="",
        tipo="destaque", dados="", atualizado_em="")


def test_posicao_gigante_pulada_sem_derrubar_lote():
    db = _DB()
    dados = SimpleNamespace(itens=[
        _item("ok-1", 0, 10),
        _item("gigante-fim", 0, INT32_MAX + 1),
        _item("gigante-inicio", INT32_MAX + 1, INT32_MAX + 2),
        _item("ok-2", 20, 30),
    ], removidos=[])
    resultado = _handler()(dados, request=None, aluno="user:1", db=db)
    assert resultado["salvos"] == 2
    assert [d.client_id for d in db.adicionados] == ["ok-1", "ok-2"]
    assert db.commits == 1


def test_posicao_legitima_no_teto_passa():
    db = _DB()
    dados = SimpleNamespace(
        itens=[_item("teto", INT32_MAX - 1, INT32_MAX)], removidos=[])
    resultado = _handler()(dados, request=None, aluno="user:1", db=db)
    assert resultado["salvos"] == 1
    assert db.adicionados[0].fim == INT32_MAX
