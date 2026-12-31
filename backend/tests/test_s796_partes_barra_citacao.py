"""S-796: parte citada em lista com barra ("incisos I/II",
"§§ 1/2", "alineas a/b", inclusive antes do artigo) so conferia
a primeira -- ou nenhuma, no plural com palavra: a segunda,
fora do trecho selecionado, escapava do escopo da questao
gerada. Lista de artigos com barra ja expandia (S-784); a de
partes e a mesma lista. Lei/ano com barra nao vira parte.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.questoes_geradas import _citacoes, _validar  # noqa: E402


def _partes(texto, campo):
    return sorted(str(c[campo]) for c in _citacoes(texto) if c[campo])


def test_barra_expande_todas_as_partes():
    assert _partes("art. 5, incisos I/II", "inciso") == ["I", "II"]
    assert _partes("art. 5, inciso I/II/III", "inciso") == ["I", "II", "III"]
    assert _partes("art. 5, §§ 1/2", "paragrafo") == ["1", "2"]
    assert _partes("art. 5, § 1/2/3", "paragrafo") == ["1", "2", "3"]
    assert _partes("art. 5, alineas a/b", "alinea") == ["a", "b"]
    assert _partes("art. 5, alinea a/b/c", "alinea") == ["a", "b", "c"]
    # forma invertida, parte antes do artigo
    assert _partes("incisos I/II do art. 5", "inciso") == ["I", "II"]
    assert _partes("§§ 1/2 do art. 5", "paragrafo") == ["1", "2"]
    assert _partes("alineas a/b do art. 5", "alinea") == ["a", "b"]
    # controles: lista ja conhecida e lei/ano intactos
    assert _partes("art. 5, incisos I e II", "inciso") == ["I", "II"]
    assert _citacoes("Lei n. 8.112/1990") == []


def test_segunda_parte_da_barra_fora_do_trecho_nao_passa():
    trecho = "Art. 5. Todos sao iguais perante a lei.\nI - homens e mulheres."
    q = {
        "statement": "Assinale a alternativa correta sobre a igualdade.",
        "options": {"A": "primeira opcao distinta",
                    "B": "segunda opcao distinta",
                    "C": "terceira opcao distinta",
                    "D": "quarta opcao distinta",
                    "E": "quinta opcao distinta"},
        "answer": "B",
        "explanation": "Os incisos I/II do art. 5 tratam da igualdade "
                       "de todos perante a lei brasileira vigente.",
        "artigo": "art. 5",
    }
    aceitas = []
    _validar([q], aceitas, set(), 5, trecho=trecho,
             labels=["art. 5, I"])
    assert aceitas == [], aceitas
