"""S-752: "gabarito apos (a) analise dos recursos" (forma
oficial comum, idem ao "apos o julgamento dos recursos" ja
aceito) vazava na alternativa E e a letra era perdida (inline,
anulada, cabeca, letras soltas, nome de arquivo e coluna CSV)."""
import unittest

from backend.tests._s738_harness import BODY, csv_com_coluna, duas_questoes
from backend.app.services.answer_key import extract_key, key_base
from backend.app.services.parsing import parse_questions


class TestS752(unittest.TestCase):
    def test_inline(self):
        for linha in ("Gabarito após análise dos recursos: B",
                      "Gabarito após a análise dos recursos: B",
                      "Gabarito após análise de recursos: B",
                      "Gabarito depois da análise dos recursos: B"):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["correct"], "B", linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_nao_vaza(self):
        r = parse_questions(
            duas_questoes("Gabarito após análise dos recursos: anulada"))
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_cabeca_entre_parenteses(self):
        texto = ("QUESTÃO 1 (Gabarito após análise dos recursos: B) "
                 f"{BODY}QUESTÃO 2. {BODY}Gabarito: A\n")
        r = parse_questions(texto)
        self.assertEqual(r["questions"][0]["correct"], "B")
        self.assertNotIn("análise", r["questions"][0]["statement"])

    def test_letras_soltas_e_nome_de_arquivo(self):
        self.assertEqual(
            extract_key("Gabarito após análise dos recursos: B C D A E"),
            {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"})
        self.assertEqual(
            key_base("prova_gabarito_apos_analise_dos_recursos.pdf"),
            "prova")
        self.assertEqual(
            key_base("gabarito_apos_analise_dos_recursos.pdf"), "")
        self.assertIsNone(
            key_base("prova_apos_analise_dos_recursos.pdf"))

    def test_coluna_csv(self):
        self.assertIn("Gabarito: B",
                      csv_com_coluna("gabarito_apos_analise_dos_recursos"))


if __name__ == "__main__":
    unittest.main()
