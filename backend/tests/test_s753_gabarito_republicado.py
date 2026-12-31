"""S-753: "gabarito republicado"/"resposta republicada"
(gabarito publicado de novo apos correcao, idem ao
"retificado/corrigido" ja aceito) vazava na alternativa E e a
letra era perdida (inline, anulada, cabeca, letras soltas, nome
de arquivo e coluna CSV)."""
import unittest

from backend.tests._s738_harness import BODY, csv_com_coluna, duas_questoes
from backend.app.services.answer_key import extract_key, key_base
from backend.app.services.parsing import parse_questions


class TestS753(unittest.TestCase):
    def test_inline_e_resposta(self):
        for linha in ("Gabarito republicado: B",
                      "Resposta republicada: B"):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["correct"], "B", linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_nao_vaza(self):
        r = parse_questions(duas_questoes("Gabarito republicado: anulada"))
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][0]["options"]["E"],
                         "quinta alternativa")

    def test_cabeca_entre_parenteses(self):
        texto = (f"QUESTÃO 1 (Gabarito republicado: B) {BODY}"
                 f"QUESTÃO 2. {BODY}Gabarito: A\n")
        r = parse_questions(texto)
        self.assertEqual(r["questions"][0]["correct"], "B")
        self.assertNotIn("republicado", r["questions"][0]["statement"])

    def test_letras_soltas_e_nome_de_arquivo(self):
        self.assertEqual(extract_key("Gabarito republicado: B C D A E"),
                         {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"})
        self.assertEqual(key_base("prova_gabarito_republicado.pdf"),
                         "prova")
        self.assertEqual(key_base("gabarito_republicado.pdf"), "")
        self.assertIsNone(key_base("prova_republicado.pdf"))

    def test_coluna_csv(self):
        for coluna in ("gabarito_republicado", "resposta_republicada"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna), coluna)


if __name__ == "__main__":
    unittest.main()
