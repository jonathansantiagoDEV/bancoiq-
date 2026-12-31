"""S-750: tabela vertical/Markdown sem titulo com linha
"2 ANULADA" (ou "| 2 | ANULADA |") derrubava a tabela inteira:
nenhum gabarito era aplicado e as linhas vazavam na E da ultima
questao. Com X no lugar ja valia; no arquivo separado
(extract_key) o mesmo formato ja era lido."""
import unittest

from backend.tests._s738_harness import tres_questoes
from backend.app.services.parsing import parse_questions


class TestS750(unittest.TestCase):
    def test_vertical_anulada(self):
        for cauda in ("1 B\n2 ANULADA\n3 D\n",
                      "1 - B\n2 - NULA\n3 - D\n",
                      "GABARITO OFICIAL\n1 B\n2 ANULADA\n3 D\n"):
            r = parse_questions(tres_questoes(cauda))
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", None, "D"], cauda)
            self.assertEqual(r["questions"][-1]["options"]["E"],
                             "quinta alternativa", cauda)

    def test_markdown_anulada(self):
        for cauda in ("| 1 | B |\n| 2 | ANULADA |\n| 3 | D |\n",
                      "| Questão | Gabarito |\n|---|---|\n"
                      "| 1 | B |\n| 2 | ANULADA |\n| 3 | D |\n"):
            r = parse_questions(tres_questoes(cauda))
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", None, "D"], cauda)
            self.assertEqual(r["questions"][-1]["options"]["E"],
                             "quinta alternativa", cauda)


if __name__ == "__main__":
    unittest.main()
