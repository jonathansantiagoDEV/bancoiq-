"""S-827: arquivo de gabarito "prova_respostas_corretas.pdf" /
"prova_gabarito_correto.pdf" (qualificador "correta(s)", ja
aceito na cabeca inline e na coluna do CSV) nao pareava: era
lido como arquivo de questoes e o gabarito nunca era aplicado.
Sem gabarito/respostas ("prova_correta.pdf") segue nao pareando."""
import unittest

from backend.app.services.answer_key import key_base


class TestS827(unittest.TestCase):
    def test_respostas_corretas_pareia(self):
        self.assertEqual(key_base("prova_respostas_corretas.pdf"),
                         "prova")
        self.assertEqual(key_base("prova_resposta_correta.pdf"),
                         "prova")
        self.assertEqual(key_base("prova_gabarito_correto.pdf"),
                         "prova")
        self.assertEqual(key_base("respostas_corretas.pdf"), "")

    def test_sem_gabarito_nao_pareia(self):
        self.assertIsNone(key_base("prova_correta.pdf"))
        self.assertIsNone(key_base("prova_corretas.pdf"))


if __name__ == "__main__":
    unittest.main()
