"""S-739: "gabarito nao oficial"/"nao-oficial" (sinonimo do
extraoficial ja aceito) vazava na E e a letra era perdida."""
import unittest

from backend.tests._s738_harness import BODY, csv_com_coluna, duas_questoes
from backend.app.services.answer_key import extract_key, key_base
from backend.app.services.parsing import parse_questions


class TestS739(unittest.TestCase):
    def test_inline_e_resposta(self):
        for linha in ("Gabarito não oficial: B",
                      "Gabarito não-oficial: B",
                      "Resposta não oficial: B"):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["correct"], "B", linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_nao_vaza(self):
        r = parse_questions(duas_questoes("Gabarito não oficial: anulada"))
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_cabeca_entre_parenteses(self):
        texto = (f"QUESTÃO 1 (Gabarito não oficial: B) {BODY}"
                 f"QUESTÃO 2. {BODY}Gabarito: A\n")
        r = parse_questions(texto)
        self.assertEqual(r["questions"][0]["correct"], "B")
        self.assertNotIn("oficial", r["questions"][0]["statement"])

    def test_letras_soltas_e_nome_de_arquivo(self):
        self.assertEqual(extract_key("Gabarito não oficial: B C D A E"),
                         {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"})
        self.assertEqual(key_base("prova_gabarito_nao_oficial.pdf"), "prova")
        self.assertEqual(key_base("gabarito_nao_oficial.pdf"), "")
        self.assertIsNone(key_base("prova_nao_oficial.pdf"))

    def test_coluna_csv(self):
        for coluna in ("gabarito_nao_oficial", "resposta_nao_oficial"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna), coluna)


if __name__ == "__main__":
    unittest.main()
