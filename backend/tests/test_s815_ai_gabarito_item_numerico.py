"""S-815: gabarito numerico qualificado da IA ("item 2",
"opcao 3", "alternativa: 4" = posicao da alternativa, como
a celula do CSV do S-801 e o numero pelado da IA do S-790)
importava a questao sem gabarito. Fora de 1..5 ou posicao
de alternativa vazia segue sem gabarito (Curadoria)."""
import sys
import types
import unittest

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", anthropic_api_key="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema aqui."
OPCOES = {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
          "E": "cinco"}


def _q(resposta, opcoes=None):
    return _merge([{"questions": [{
        "number": 1, "statement": ENUNCIADO,
        "options": opcoes or OPCOES, "answer": resposta}]}])


class TestS815(unittest.TestCase):
    def test_item_opcao_alternativa_numericos(self):
        for resposta, letra in (("item 2", "B"), ("opção 3", "C"),
                                ("alternativa: 4", "D"),
                                ("item 5", "E")):
            r = _q(resposta)
            self.assertEqual(r["found"], 1, resposta)
            self.assertEqual(r["questions"][0]["correct"], letra,
                             resposta)
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO, "options": OPCOES,
            "answer": None}], "answer_key": {"1": "item 2"}}])
        self.assertEqual(r["questions"][0]["correct"], "B")

    def test_invalido_segue_sem_gabarito(self):
        for resposta in ("item 0", "item 6", "item 12"):
            r = _q(resposta)
            self.assertEqual(r["found"], 1, resposta)
            self.assertIsNone(r["questions"][0]["correct"],
                              resposta)
        # posicao de alternativa vazia nao prova gabarito
        r = _q("item 5", {"A": "um", "B": "dois"})
        self.assertIsNone(r["questions"][0]["correct"])


if __name__ == "__main__":
    unittest.main()
