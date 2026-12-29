"""S-567: celula de gabarito do CSV com letra + texto da
alternativa ("B) dois", "B - dois", "(B) dois") ficava sem
gabarito, embora a letra sozinha ("B") e o texto exato sozinho
("dois") ja valessem -- e o formato que planilha/exportacao de
material comentado grava na coluna de gabarito. So vale quando
o texto confere exatamente com a alternativa da letra: texto
de outra alternativa (conflito) ou texto qualquer continua sem
gabarito (Curadoria), nunca inventa."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.ingestion import _csv_texto  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_CAB = "enunciado;a;b;c;d;e;gabarito\n"
_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(gab):
    r = parse_questions(_csv_texto(_CAB + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]["correct"]


def test_csv_letra_mais_texto_exato_da_alternativa():
    for gab in ("B) dois", "B - dois", "(B) dois", "B: dois", "b) Dois"):
        assert _correct(gab) == "B", gab


def test_csv_letra_com_texto_conflitante_ou_qualquer_sem_gabarito():
    # "tres" e o texto da C: letra e texto discordam, nao escolhe
    for gab in ("B) tres", "B) texto qualquer", "B ou C"):
        assert _correct(gab) is None, gab


if __name__ == "__main__":
    test_csv_letra_mais_texto_exato_da_alternativa()
    test_csv_letra_com_texto_conflitante_ou_qualquer_sem_gabarito()
    print("S-567 OK")
