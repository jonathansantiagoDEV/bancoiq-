"""S-801: gabarito numerico na celula do CSV ("2", "item 2",
"opcao 2" = segunda alternativa, como alternativa_1..5 do
S-531 e o gabarito numerico da IA do S-790) importava a
questao sem gabarito. Fora de 1..5 ou posicao de alternativa
vazia segue sem gabarito (Curadoria, nunca inventa)."""
import unittest

from backend.tests._s738_harness import csv_com_coluna  # noqa: F401
from backend.app.services.ingestion import _csv_texto


def _csv(gabarito, opcoes="um;dois;tres;quatro;cinco"):
    return _csv_texto(
        "enunciado;A;B;C;D;E;gabarito\n"
        f"Assinale a correta sobre o tema aqui?;{opcoes};"
        f"{gabarito}\n", ".csv")


class TestS801(unittest.TestCase):
    def test_numero_e_posicao_da_alternativa(self):
        for celula, letra in (("1", "A"), ("2", "B"), ("5", "E"),
                              ("item 2", "B"), ("opção 3", "C"),
                              ("alternativa 4", "D")):
            self.assertIn(f"Gabarito: {letra}", _csv(celula),
                          celula)

    def test_invalido_segue_sem_gabarito(self):
        for celula in ("0", "6", "item 0", "item 6"):
            self.assertNotIn("Gabarito:", _csv(celula), celula)
        # posicao de alternativa vazia nao prova gabarito
        self.assertNotIn("Gabarito:",
                         _csv("5", "um;dois;;;"))


if __name__ == "__main__":
    unittest.main()
