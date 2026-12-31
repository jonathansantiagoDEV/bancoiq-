"""S-839: arquivo de gabarito "prova_folha_de_respostas.pdf" /
"prova_folha_de_gabarito.pdf" (titulo "Folha de respostas" ja
aceito na tabela GAB_HEADING) pareava com base errada
("prova_folha_de") e o gabarito nunca era aplicado na prova;
o pelado pareava com base "folha_de". Sem respostas/gabarito
("prova_folha.pdf", "folha_de_prova.pdf") segue nao pareando."""
import unittest

from backend.app.services.answer_key import key_base


class TestS839(unittest.TestCase):
    def test_folha_de_respostas_pareia(self):
        self.assertEqual(
            key_base("prova_folha_de_respostas.pdf"), "prova")
        self.assertEqual(
            key_base("prova_folha_de_gabarito.pdf"), "prova")
        self.assertEqual(
            key_base("prova_folha_de_respostas_oficiais.pdf"),
            "prova")
        self.assertEqual(key_base("folha_de_respostas.pdf"), "")

    def test_sem_respostas_nao_pareia(self):
        self.assertIsNone(key_base("prova_folha.pdf"))
        self.assertIsNone(key_base("folha_de_prova.pdf"))


if __name__ == "__main__":
    unittest.main()
