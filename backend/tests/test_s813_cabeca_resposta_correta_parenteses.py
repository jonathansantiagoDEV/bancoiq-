"""S-813: gabarito entre parenteses na cabeca da questao com
"resposta/alternativa correta/certa" ("Questao 1. (Resposta
correta: B) Assinale...") vazava grudado no enunciado e a
letra era perdida, embora "(Gabarito: B)" (S-625) e a linha
solta "Resposta correta: B" ja valessem. Duplo
("(Resposta correta: B ou C)") segue sem gabarito."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


class TestS813(unittest.TestCase):
    def test_resposta_e_alternativa_correta_na_cabeca(self):
        r = parse_questions(
            f"QUESTÃO 1. (Resposta correta: B) {BODY}"
            f"QUESTÃO 2. (Alternativa correta: A) {BODY}"
            f"QUESTÃO 3. [Resposta certa: C] {BODY}")
        self.assertEqual(r["found"], 3)
        self.assertEqual([q["correct"] for q in r["questions"]],
                         ["B", "A", "C"])
        for q in r["questions"]:
            self.assertTrue(
                q["statement"].startswith("Assinale"), q)
            self.assertNotIn("correta:", q["statement"])
            self.assertNotIn("certa:", q["statement"])

    def test_duplo_na_cabeca_nao_inventa(self):
        r = parse_questions(
            f"QUESTÃO 1. (Resposta correta: B ou C) {BODY}"
            f"QUESTÃO 2. {BODY}Gabarito: A\n")
        self.assertEqual(r["found"], 2)
        self.assertIsNone(r["questions"][0]["correct"])
        self.assertEqual(r["questions"][1]["correct"], "A")


if __name__ == "__main__":
    unittest.main()
