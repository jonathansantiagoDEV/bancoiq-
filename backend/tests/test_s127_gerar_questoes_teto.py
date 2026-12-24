"""S-127: GerarQuestoesIn sem teto — articles/excluir_ids gigantes
entravam na rota publica do banco de ineditas e nas de geracao IA
(mesma classe do S-125: entrada de texto/lista sem max_length).
Tetos generosos: selecao real de artigos cabe em 4000 caracteres e
ids ja vistos em 2000 itens de ate 64 caracteres."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import GerarQuestoesIn


def test_articles_gigante_recusado():
    try:
        GerarQuestoesIn(articles="5," * 5000)
    except ValidationError:
        return
    raise AssertionError("articles gigante aceito sem teto")


def test_excluir_ids_gigante_recusado():
    try:
        GerarQuestoesIn(articles="5", excluir_ids=["x" * 200] * 3000)
    except ValidationError:
        return
    raise AssertionError("excluir_ids gigante aceito sem teto")


def test_uso_legitimo_inalterado():
    data = GerarQuestoesIn(
        articles=", ".join(str(n) for n in range(1, 251)),
        quantidade=20, excluir_ids=[f"q{i}" for i in range(500)])
    assert data.quantidade == 20
    assert len(data.excluir_ids) == 500
