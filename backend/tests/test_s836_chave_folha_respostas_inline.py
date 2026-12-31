"""S-836: cabeca inline "Chave de respostas: B" / "Folha de
respostas: B" (titulos ja aceitos na tabela GAB_HEADING e, a
chave, no nome do arquivo S-518) vazava grudada na alternativa
E e a letra era perdida, embora "Quadro de respostas: B" e
"Chave de correcao: B" (S-791) ja valessem. Anulada na mesma
cabeca idem; duplo ("B ou C") segue sem gabarito."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


def _q(linha_gabarito):
    return parse_questions(
        f"QUESTÃO 1. {BODY}{linha_gabarito}\n"
        f"QUESTÃO 2. {BODY}Gabarito: A\n")


class TestS836(unittest.TestCase):
    def test_chave_e_folha_de_respostas(self):
        for linha in ("Chave de respostas: B",
                      "Folha de respostas: B",
                      "Folha de gabarito: B"):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_anulada_e_duplo_nao_inventam(self):
        for linha in ("Chave de respostas: anulada",
                      "Folha de respostas: B ou C"):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertIsNone(r["questions"][0]["correct"], linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)


if __name__ == "__main__":
    unittest.main()
