"""S-776: cabeca de comentario "Solucao (comentada/da questao):"
(sinonimo da "Resolucao" ja aceita) e qualificador de autoria
"da banca examinadora/organizadora", "da organizadora", "da
comissao examinadora" e "oficial da banca" (a "da banca" ja
valia) vazavam grudados na alternativa E e o comentario se
perdia."""
import unittest

from backend.tests._s738_harness import duas_questoes
from backend.app.services.parsing import parse_questions


class TestS776(unittest.TestCase):
    def test_solucao_eh_comentario(self):
        for linha in (
                "Solução: o texto legal prevê isso aqui mesmo.",
                "Solução comentada: o texto legal prevê isso aqui.",
                "Solução da questão: o texto legal prevê isso aqui."):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)
            self.assertEqual(r["questions"][0]["explanation"],
                             "o texto legal prevê isso aqui."
                             if "mesmo" not in linha else
                             "o texto legal prevê isso aqui mesmo.",
                             linha)

    def test_autoria_da_banca_examinadora(self):
        for linha in (
                "Comentário da banca examinadora: o texto prevê isso.",
                "Explicação da organizadora: o texto legal prevê isso.",
                "Justificativa da comissão examinadora: o texto prevê.",
                "Correção da banca organizadora: o texto prevê isso.",
                "Comentário oficial da banca: o texto legal prevê isso."):
            r = parse_questions(duas_questoes(linha))
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)
            self.assertTrue(r["questions"][0]["explanation"], linha)
            self.assertNotIn("banca", r["questions"][0]["options"]["E"],
                             linha)


if __name__ == "__main__":
    unittest.main()
