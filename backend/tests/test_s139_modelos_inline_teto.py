"""S-139 (reauditoria leves): modelos inline do main.py sem teto.

_DestaqueIn/_DestaquesSyncIn, _NotaTopicoIn e _ItemGrifoIn aceitavam
texto gigante em todos os campos: o handler trunca/recusa depois
(client_id 80, scope 160, texto 4000, dados >80000 recusado, nota de
topico disciplina 120/topico 160), mas o gigante era parseado e
varrido inteiro a cada pedido, destoando dos schemas ja com teto
(S-131/S-132/S-133/S-135). Tetos generosos acima das truncagens,
preservando a recusa amigavel de dados >80000 (teto 200000).

O pacote parcial nao importa app.main inteiro; o teste extrai as
classes via AST e executa so elas.
"""
import ast
from pathlib import Path
from typing import Annotated, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
NOMES = {"_DestaqueIn", "_DestaquesSyncIn", "_NotaTopicoIn", "_ItemGrifoIn"}


def _modelos():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    nos = [no for no in arvore.body
           if isinstance(no, ast.ClassDef) and no.name in NOMES]
    assert {no.name for no in nos} == NOMES
    modulo = ast.Module(body=nos, type_ignores=[])
    # S-429: _DestaqueIn ganhou @_field_validator (S-420) e a
    # fixture nao injetava o nome: os 2 testes quebravam no exec.
    espaco = {"_BaseModel": BaseModel, "_Field": Field,
              "_field_validator": field_validator,
              "Annotated": Annotated, "Optional": Optional}
    exec(compile(modulo, str(MAIN), "exec"), espaco)
    return espaco


def _recusa(modelo, **campos):
    try:
        modelo(**campos)
    except ValidationError:
        return True
    return False


def test_gigantes_recusados():
    m = _modelos()
    g = "x" * 300_000
    assert _recusa(m["_DestaqueIn"], client_id=g, scope="lei:cf")
    assert _recusa(m["_DestaqueIn"], client_id="a", scope=g)
    assert _recusa(m["_DestaqueIn"], client_id="a", scope="s", texto=g)
    assert _recusa(m["_DestaqueIn"], client_id="a", scope="s", dados=g)
    assert _recusa(m["_DestaqueIn"], client_id="a", scope="s", nota=g)
    assert _recusa(m["_DestaquesSyncIn"], removidos=[g])
    assert _recusa(m["_NotaTopicoIn"], disciplina=g, topico="t")
    assert _recusa(m["_NotaTopicoIn"], disciplina="d", topico="t", texto=g)
    assert _recusa(m["_ItemGrifoIn"], ref=g)
    assert _recusa(m["_ItemGrifoIn"], ref="r", titulo=g)


def test_legitimos_aceitos():
    m = _modelos()
    d = m["_DestaqueIn"](client_id="abc-123", scope="lei:cf88",
                         inicio=10, fim=40, texto="art. 5o",
                         dados="x" * 80_000)  # limite do handler segue
    assert d.cor == "amarelo" and d.tipo == "destaque"
    s = m["_DestaquesSyncIn"](itens=[d], removidos=["abc-123"])
    assert len(s.itens) == 1
    n = m["_NotaTopicoIn"](disciplina="Direito Constitucional",
                           topico="Art. 37", texto="revisar prazos")
    assert n.texto
    i = m["_ItemGrifoIn"](ref="lei:cf88:37", titulo="Art. 37",
                          disciplina="Constitucional", topico="Adm. Publica")
    assert i.ref
