"""S-741: tabela Markdown de gabarito sem titulo no fim do arquivo
("| Questao | Gabarito |" + linhas "| 1 | B |") vazava na E da
ultima questao e nenhum gabarito era aplicado; no arquivo
separado (extract_key) o mesmo formato ja era lido."""
import unittest

from backend.tests._s738_harness import tres_questoes
from backend.app.services.parsing import parse_questions

TABELA = ("| Questão | Gabarito |\n|---|---|\n"
          "| 1 | B |\n| 2 | C |\n| 3 | D |\n")


class TestS741(unittest.TestCase):
    def test_tabela_markdown_sem_titulo(self):
        r = parse_questions(tres_questoes(TABELA))
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "C", "D"])
        self.assertEqual(r["questions"][-1]["options"]["E"],
                         "quinta alternativa")

    def test_linhas_markdown_sem_cabecalho(self):
        r = parse_questions(tres_questoes("| 1 | B |\n| 2 | C |\n| 3 | D |\n"))
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "C", "D"])
        self.assertEqual(r["questions"][-1]["options"]["E"],
                         "quinta alternativa")


if __name__ == "__main__":
    unittest.main()
