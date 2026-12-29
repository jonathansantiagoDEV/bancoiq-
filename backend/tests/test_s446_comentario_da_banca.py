"""S-446: "Comentario da banca:" / "Justificativa da banca:" /
"Resolucao comentada:" vazavam grudados na alternativa E e a
explicacao ficava vazia — o EXPL_START so aceitava qualificador
"do gabarito"/"da questao". Qualificador de autoria/formato
(da banca, do professor, oficial, comentada) e a mesma cabeca
de comentario. "Gabarito comentado: B" continua sendo gabarito
inline, nao comentario (nao perder a letra)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions


def _questao(tail):
    return ("1. Assinale a alternativa correta sobre o tema "
            "apresentado no enunciado.\n"
            "A) primeira opcao\nB) segunda opcao\n"
            "C) terceira opcao\nD) quarta opcao\n"
            "E) quinta opcao\nGabarito: B\n" + tail +
            "\n\n2. Assinale a alternativa correta sobre o tema "
            "apresentado no enunciado.\n"
            "A) primeira opcao\nB) segunda opcao\n"
            "C) terceira opcao\nD) quarta opcao\n"
            "E) quinta opcao\nGabarito: C")


def test_comentario_da_banca_vira_explicacao_sem_vazar_na_e():
    for cabeca in ("Comentário da banca", "Justificativa da banca",
                   "Explicação da banca", "Fundamentação da banca",
                   "Comentário do professor", "Comentário oficial",
                   "Resolução comentada"):
        r = parse_questions(_questao(f"{cabeca}: porque sim, "
                                     "conforme a lei."))
        q = r["questions"][0]
        assert q["options"]["E"] == "quinta opcao", cabeca
        assert q["explanation"] == "porque sim, conforme a lei.", cabeca
        assert q["correct"] == "B", cabeca


def test_gabarito_comentado_com_letra_continua_gabarito():
    texto = ("1. Assinale a alternativa correta sobre o tema "
             "apresentado no enunciado.\n"
             "A) primeira opcao\nB) segunda opcao\n"
             "C) terceira opcao\nD) quarta opcao\n"
             "E) quinta opcao\nGabarito comentado: B")
    q = parse_questions(texto)["questions"][0]
    assert q["correct"] == "B"
    assert q["options"]["E"] == "quinta opcao"
