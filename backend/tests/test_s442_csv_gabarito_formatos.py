"""S-442: gabarito de CSV em formato ja aceito nos outros caminhos
ficava sem gabarito: "Verdadeiro"/"Falso" (S-371 no texto),
"[B]"/"letra [b]" (S-419) e "opção b" (ANSWER_INLINE). A questao
ia p/ Curadoria perdendo o gabarito que estava no arquivo.
Duplo/anulada continuam sem gabarito (nunca inventar)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import _csv_texto
from app.services.parsing import parse_questions

_CAB = ("enunciado;alternativa_a;alternativa_b;alternativa_c;"
        "alternativa_d;alternativa_e;gabarito\n")
_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _correct(gab, cab=_CAB, linha=_LINHA):
    r = parse_questions(_csv_texto(cab + linha.format(gab=gab), ".csv"))
    assert r["found"] == 1, (gab, r)
    return r["questions"][0]["correct"]


def test_csv_colchete_e_opcao():
    for gab in ("[B]", "letra [b]", "opção b", "opcao B"):
        assert _correct(gab) == "B", gab


def test_csv_verdadeiro_falso_certo_errado():
    cab = "enunciado;alternativa_a;alternativa_b;gabarito\n"
    linha = ("Julgue o item a seguir sobre o tema apresentado no "
             "enunciado.;Certo;Errado;{gab}\n")
    assert _correct("Verdadeiro", cab, linha) == "A"
    assert _correct("Falso", cab, linha) == "B"


def test_csv_duplo_e_anulada_continuam_sem_gabarito():
    for gab in ("B ou C", "anulada", "X"):
        assert _correct(gab) is None, gab
