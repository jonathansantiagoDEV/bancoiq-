"""S-763: "cancelada" (sinonimo de anulada) nao era lida:
"Gabarito: cancelada"/"Questao cancelada" vazavam na E, a
linha "2 CANCELADA" derrubava a tabela vertical/Markdown/
titulada inteira no parser e a sequencia de letras soltas
("B CANCELADA D") devolvia {} no arquivo separado, embora
ANULADA/NULA ja valessem em todos esses lugares."""
import unittest

from backend.tests._s738_harness import duas_questoes, tres_questoes
from backend.app.services.answer_key import extract_key
from backend.app.services.parsing import parse_questions


class TestS763(unittest.TestCase):
    def test_inline_nao_vaza(self):
        for linha in ("Gabarito: cancelada",
                      "Questão cancelada",
                      "Gabarito: questão cancelada"):
            r = parse_questions(duas_questoes(linha))
            self.assertIsNone(r["questions"][0]["correct"], linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_tabela_com_cancelada(self):
        for cauda in ("1 B\n2 CANCELADA\n3 D\n",
                      "1 - B\n2 - cancelada\n3 - D\n",
                      "| 1 | B |\n| 2 | CANCELADA |\n| 3 | D |\n",
                      "GABARITO OFICIAL\n1 B\n2 CANCELADA\n3 D\n"):
            r = parse_questions(tres_questoes(cauda))
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", None, "D"], cauda)
            self.assertEqual(r["questions"][-1]["options"]["E"],
                             "quinta alternativa", cauda)

    def test_letras_soltas_arquivo_separado(self):
        esperado = {1: "B", 3: "D", 4: "A", 5: "E"}
        self.assertEqual(extract_key("B CANCELADA D A E"), esperado)
        self.assertEqual(extract_key("Gabarito: B CANCELADA D A E"),
                         esperado)


if __name__ == "__main__":
    unittest.main()
