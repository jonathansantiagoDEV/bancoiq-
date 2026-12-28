"""S-381: gabarito nos formatos "1/B 2/C..." e "1_b 2_c..."
nao era lido nem no arquivo separado (extract_key={}) nem na
tabela com titulo dentro do arquivo de questoes. Frase com
barra/underscore nao pode inventar gabarito (criterio denso)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")
_ESPERADO = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E", 6: "B"}


def _base(n):
    return "".join(
        f"QUESTÃO {i}\nEnunciado da questao {i} sobre o tema "
        f"proposto para analise.\n{_OPTS}\n" for i in range(1, n + 1))


def test_extract_key_barra_e_underscore():
    assert extract_key("1/B 2/C 3/D 4/A 5/E 6/B") == _ESPERADO
    assert extract_key("1_b 2_c 3_d 4_a 5_e 6_b") == _ESPERADO
    assert extract_key("1/B\n2/C\n3/D\n4/A\n5/E\n6/B\n") == _ESPERADO
    assert extract_key("1_b\n2_c\n3_d\n4_a\n5_e\n6_b\n") == _ESPERADO


def test_tabela_com_titulo_barra_underscore():
    for tabela in ("1/B 2/C 3/D 4/A 5/E 6/B",
                   "1_b 2_c 3_d 4_a 5_e 6_b"):
        r = parse_questions(_base(6) + "\nGABARITO\n" + tabela + "\n")
        assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r
        assert r["questions"][-1]["options"]["E"] == \
            "quinta alternativa", r


def test_frase_com_barra_nao_inventa():
    assert extract_key(
        "A questao 1/b trata do artigo 5 da lei e a questao 2/c "
        "trata do prazo previsto no edital do concurso.") == {}
