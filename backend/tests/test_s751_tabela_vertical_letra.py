"""S-751: tabela vertical/Markdown sem titulo com valor
"letra B"/"alternativa B" vazava inteira na E da ultima questao
e nenhum gabarito era aplicado; no arquivo separado
(extract_key) e no par denso o mesmo formato ja era lido."""
import unittest

from backend.tests._s738_harness import tres_questoes
from backend.app.services.parsing import parse_questions


class TestS751(unittest.TestCase):
    def test_vertical_letra_alternativa(self):
        for cauda in ("1 - letra B\n2 - letra C\n3 - letra D\n",
                      "1) alternativa B\n2) alternativa C\n"
                      "3) alternativa D\n"):
            r = parse_questions(tres_questoes(cauda))
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", "C", "D"], cauda)
            self.assertEqual(r["questions"][-1]["options"]["E"],
                             "quinta alternativa", cauda)

    def test_markdown_letra(self):
        cauda = ("| Questão | Gabarito |\n|---|---|\n"
                 "| 1 | letra B |\n| 2 | letra C |\n| 3 | letra D |\n")
        r = parse_questions(tres_questoes(cauda))
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "C", "D"])
        self.assertEqual(r["questions"][-1]["options"]["E"],
                         "quinta alternativa")


if __name__ == "__main__":
    unittest.main()
