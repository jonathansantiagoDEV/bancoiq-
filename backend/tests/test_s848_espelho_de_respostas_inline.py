"""S-848: cabeca inline "Espelho de respostas: B" (titulo
comum do gabarito publicado pela banca, sinonimo do "Quadro/
Chave/Folha de respostas" ja aceitos S-791/S-836) vazava
grudada na alternativa E e a letra era perdida. Anulada na
mesma cabeca idem; duplo ("B ou C") segue sem gabarito."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


def _q(linha_gabarito):
    return parse_questions(
        f"QUESTÃO 1. {BODY}{linha_gabarito}\n"
        f"QUESTÃO 2. {BODY}Gabarito: A\n")


class TestS848(unittest.TestCase):
    def test_espelho_de_respostas(self):
        for linha in ("Espelho de respostas: B",
                      "Espelho de gabarito: B"):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_e_duplo_nao_inventam(self):
        for linha in ("Espelho de respostas: anulada",
                      "Espelho de respostas: B ou C"):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertIsNone(r["questions"][0]["correct"], linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)


if __name__ == "__main__":
    unittest.main()
