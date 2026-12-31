"""S-800: alternativa "A:texto" (dois-pontos sem espaco, extracao
de PDF) nao era alternativa: a prova inteira voltava found=0,
embora "A: texto" ja valesse. So com letra apos os dois-pontos:
"A:30" (hora/placar) nao vira alternativa."""
import unittest

from backend.app.services.parsing import parse_questions

BODY = ("Assinale a alternativa correta sobre o tema "
        "apresentado no enunciado da questão.\n")
OPTS = ("A:primeira alternativa\nB:segunda alternativa\n"
        "C:terceira alternativa\nD:quarta alternativa\n"
        "E:quinta alternativa\n")


class TestS800(unittest.TestCase):
    def test_por_linha(self):
        r = parse_questions(
            f"QUESTÃO 1. {BODY}{OPTS}Gabarito: B\n"
            f"QUESTÃO 2. {BODY}{OPTS}Gabarito: A\n")
        self.assertEqual(r["found"], 2)
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "A"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_na_mesma_linha(self):
        r = parse_questions(
            f"QUESTÃO 1. {BODY}"
            "A:primeira B:segunda C:terceira D:quarta E:quinta\n"
            "Gabarito: C\n"
            f"QUESTÃO 2. {BODY}{OPTS}Gabarito: A\n")
        self.assertEqual(r["found"], 2)
        self.assertEqual(r["questions"][0]["correct"], "C")
        self.assertEqual(r["questions"][0]["options"]["B"],
                         "segunda")

    def test_dois_pontos_com_numero_nao_e_alternativa(self):
        # "A:30" no enunciado nao desloca as alternativas reais
        r = parse_questions(
            f"QUESTÃO 1. {BODY}O placar A:30 foi registrado.\n"
            "A) primeira\nB) segunda\nC) terceira\n"
            "D) quarta\nE) quinta\nGabarito: B\n"
            f"QUESTÃO 2. {BODY}{OPTS}Gabarito: A\n")
        self.assertEqual(r["found"], 2)
        self.assertEqual(r["questions"][0]["options"]["A"],
                         "primeira")
        self.assertEqual(r["questions"][0]["correct"], "B")


if __name__ == "__main__":
    unittest.main()
