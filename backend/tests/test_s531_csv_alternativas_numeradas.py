"""S-531: coluna de alternativa numerada no CSV
("alternativa_1".."alternativa_5", "opcao1".."opcao5") nao era
reconhecida -- a planilha inteira importava zero questoes,
embora "alternativa_a".."alternativa_e" ja valessem e a ordem
1..5 seja a mesma sequencia A..E. Gabarito duplo/anulada na
celula continuam sem gabarito (nunca inventar)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import _csv_texto
from app.services.parsing import parse_questions

_LINHA = ("Enunciado longo da questao para analise do candidato "
          "aqui presente.;um;dois;tres;quatro;cinco;{gab}\n")


def _questao(cabecalho, gab="C"):
    r = parse_questions(
        _csv_texto(cabecalho + "\n" + _LINHA.format(gab=gab), ".csv"))
    assert r["found"] == 1, (cabecalho, gab, r)
    return r["questions"][0]


def test_alternativas_numeradas_viram_a_e():
    for cab in (
            "enunciado;alternativa_1;alternativa_2;alternativa_3;"
            "alternativa_4;alternativa_5;gabarito",
            "enunciado;opcao1;opcao2;opcao3;opcao4;opcao5;gabarito"):
        q = _questao(cab)
        assert q["correct"] == "C", cab
        assert q["options"] == {"A": "um", "B": "dois", "C": "tres",
                                "D": "quatro", "E": "cinco"}, cab


def test_alternativas_numeradas_duplo_e_anulada_sem_gabarito():
    cab = ("enunciado;alternativa_1;alternativa_2;alternativa_3;"
           "alternativa_4;alternativa_5;gabarito")
    for gab in ("C ou D", "anulada", "X"):
        assert _questao(cab, gab)["correct"] is None, gab
