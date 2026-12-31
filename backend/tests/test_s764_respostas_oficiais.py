"""S-764: cabeca no plural "respostas oficiais"/"gabaritos
oficiais" vazava na alternativa E e a letra era perdida
(inline, anulada, cabeca entre parenteses e coluna CSV), e o
titulo "GABARITOS OFICIAIS" vazava na E da ultima questao;
no singular, nas letras soltas e no nome de arquivo o mesmo
formato ja era lido."""
import unittest

from backend.tests._s738_harness import (BODY, csv_com_coluna,
                                          duas_questoes, tres_questoes)
from backend.app.services.parsing import parse_questions


class TestS764(unittest.TestCase):
    def test_inline_plural(self):
        for linha in ("Respostas oficiais: B",
                      "Gabaritos oficiais: B"):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["correct"], "B", linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_nao_vaza(self):
        r = parse_questions(
            duas_questoes("Respostas oficiais: anulada"))
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_cabeca_entre_parenteses(self):
        texto = (f"QUESTÃO 1 (Respostas oficiais: B) {BODY}"
                 f"QUESTÃO 2. {BODY}Gabarito: A\n")
        r = parse_questions(texto)
        self.assertEqual(r["questions"][0]["correct"], "B")
        self.assertNotIn("oficiais", r["questions"][0]["statement"])

    def test_titulo_tabela_plural(self):
        cauda = "GABARITOS OFICIAIS\n1 B\n2 C\n3 D\n"
        r = parse_questions(tres_questoes(cauda))
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "C", "D"])
        self.assertEqual(r["questions"][-1]["options"]["E"],
                         "quinta alternativa")

    def test_coluna_csv(self):
        for coluna in ("respostas_oficiais", "gabaritos_oficiais"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna), coluna)


if __name__ == "__main__":
    unittest.main()
