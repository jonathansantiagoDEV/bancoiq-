"""S-181 varredura 2026-12-24: comentarios oficiais, casamento seguro.

_casa casava sem enunciado dos dois lados: item do catalogo sem
enunciado (ou questao importada com enunciado vazio) casava com
qualquer oficial do mesmo orgao/ano/nivel, e o comentario de outra
questao podia ser gravado nela. Item malformado do catalogo (nao
dict, comentario/ano nao texto) derrubava aplicar inteiro no boot
e apos importar prova. Sem casamento inequivoco, nao inventa.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import comentarios_oficiais as co


def _q(**kw):
    base = dict(fonte="oficial_fcc", orgao="TJMA", year=2019,
                nivel="superior",
                statement="Assinale a alternativa correta sobre atos "
                          "administrativos e seus atributos legais.",
                option_a="presuncao de legitimidade", option_b="x",
                option_c="y", option_d="z", option_e="w",
                correct_option="A")
    base.update(kw)
    return SimpleNamespace(**base)


def _item(**kw):
    base = dict(orgao="TJMA", ano=2019, nivel="superior",
                enunciado="Assinale a alternativa correta sobre atos "
                          "administrativos e seus atributos legais.",
                alts={"A": "presuncao de legitimidade"}, gab="A",
                comentario="comentario real")
    base.update(kw)
    return base


def test_casamento_legitimo_segue():
    assert co._casa(_item(), _q()) is True


def test_item_sem_enunciado_nao_casa():
    assert co._casa(_item(enunciado="", alts={}), _q()) is False
    assert co._casa(_item(enunciado="   ", alts={}), _q()) is False


def test_questao_sem_enunciado_nao_casa():
    assert co._casa(_item(alts={}), _q(statement="")) is False
    assert co._casa(_item(alts={}), _q(statement=None)) is False


def test_enunciado_diferente_nao_casa():
    assert co._casa(_item(enunciado="Outra questao qualquer sobre "
                                    "licitacoes e contratos publicos."),
                    _q()) is False


def test_item_malformado_nao_derruba():
    # ano/comentario/alts fora do tipo nao podem estourar o casamento
    assert co._casa(_item(ano="dois mil"), _q()) is False
    assert co._casa(_item(alts=["A"]), _q()) is True
    assert co._norm(123) == ""
    assert co._norm(None) == ""


def test_carregar_so_lista_de_dicts(monkeypatch=None):
    import json
    import tempfile
    dados = {"questoes": [_item(), "lixo", 42, None]}
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "c.json"
        p.write_text(json.dumps(dados), encoding="utf-8")
        velho_path, velho_cache = co.DATA_PATH, co._cache
        try:
            co.DATA_PATH, co._cache = p, None
            itens = co.carregar()
            assert len(itens) == 1 and itens[0]["gab"] == "A"
            p.write_text(json.dumps({"questoes": "nao-lista"}),
                         encoding="utf-8")
            co._cache = None
            assert co.carregar() == []
        finally:
            co.DATA_PATH, co._cache = velho_path, velho_cache


if __name__ == "__main__":
    test_casamento_legitimo_segue()
    test_item_sem_enunciado_nao_casa()
    test_questao_sem_enunciado_nao_casa()
    test_enunciado_diferente_nao_casa()
    test_item_malformado_nao_derruba()
    test_carregar_so_lista_de_dicts()
    print("s181 OK")
