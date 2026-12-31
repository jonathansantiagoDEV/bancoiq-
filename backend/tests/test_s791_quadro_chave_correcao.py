"""S-791: "quadro de respostas"/"chave de correcao" (titulo ja
aceito em tabela, GAB_HEADING) nao valia inline nem nas letras
soltas, e o arquivo "prova_quadro_de_respostas.pdf" pareava com
a base errada "prova_quadro_de" (o pelado, com "quadro_de");
"prova_chave_de_correcao.pdf" nem pareava."""
import unittest

from backend.tests._s738_harness import csv_com_coluna, duas_questoes
from backend.app.services.answer_key import extract_key, key_base
from backend.app.services.parsing import parse_questions


class TestS791(unittest.TestCase):
    def test_inline_e_resposta(self):
        for linha in ("Quadro de respostas: B",
                      "Chave de correção: B",
                      "Quadro de respostas: anulada",
                      "Chave de correção: anulada"):
            r = parse_questions(duas_questoes(linha))
            esperado = None if "anulada" in linha else "B"
            self.assertEqual(r["questions"][0]["correct"], esperado,
                             linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_letras_soltas_e_nome_de_arquivo(self):
        self.assertEqual(extract_key("Quadro de respostas: B C D"),
                         {1: "B", 2: "C", 3: "D"})
        self.assertEqual(extract_key("Chave de correção: B C D"),
                         {1: "B", 2: "C", 3: "D"})
        self.assertEqual(key_base("prova_quadro_de_respostas.pdf"),
                         "prova")
        self.assertEqual(key_base("quadro_de_respostas.pdf"), "")
        self.assertEqual(key_base("prova_chave_de_correcao.pdf"),
                         "prova")
        self.assertEqual(key_base("chave_de_correcao.pdf"), "")
        for coluna in ("quadro_de_respostas", "chave_de_correcao"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna),
                          coluna)
        # sem respostas/correcao nao e arquivo de gabarito
        self.assertIsNone(key_base("prova_quadro.pdf"))
        self.assertIsNone(key_base("prova_chave.pdf"))


if __name__ == "__main__":
    unittest.main()
