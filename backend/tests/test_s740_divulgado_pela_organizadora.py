"""S-740: "gabarito divulgado/publicado pela organizadora/comissao"
idem ao "pela banca" ja aceito; vazava na E e a letra era perdida."""
import unittest

from backend.tests._s738_harness import BODY, csv_com_coluna, duas_questoes
from backend.app.services.answer_key import extract_key, key_base
from backend.app.services.parsing import parse_questions


class TestS740(unittest.TestCase):
    def test_inline_e_resposta(self):
        for linha in ("Gabarito divulgado pela organizadora: B",
                      "Gabarito publicado pela comissão examinadora: B",
                      "Resposta divulgada pela organizadora: B",
                      "Resposta publicada pela comissão organizadora: B"):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["correct"], "B", linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_nao_vaza(self):
        r = parse_questions(
            duas_questoes("Gabarito divulgado pela organizadora: anulada"))
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_cabeca_entre_parenteses(self):
        texto = ("QUESTÃO 1 (Gabarito divulgado pela organizadora: B) "
                 f"{BODY}QUESTÃO 2. {BODY}Gabarito: A\n")
        r = parse_questions(texto)
        self.assertEqual(r["questions"][0]["correct"], "B")
        self.assertNotIn("organizadora", r["questions"][0]["statement"])

    def test_letras_soltas_e_nome_de_arquivo(self):
        self.assertEqual(
            extract_key("Gabarito divulgado pela organizadora: B C D A E"),
            {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"})
        self.assertEqual(
            key_base("prova_gabarito_divulgado_pela_organizadora.pdf"),
            "prova")
        self.assertEqual(
            key_base("gabarito_publicado_pela_comissao_examinadora.pdf"),
            "")
        self.assertIsNone(key_base("prova_divulgado_pela_organizadora.pdf"))

    def test_coluna_csv(self):
        for coluna in ("gabarito_divulgado_pela_organizadora",
                       "resposta_publicada_pela_comissao_examinadora"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna), coluna)


if __name__ == "__main__":
    unittest.main()
