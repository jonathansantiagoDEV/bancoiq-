"""S-790: gabarito numerico da IA (answer=2, "2" ou
answer_key {"1": 2} = segunda alternativa, como as colunas
alternativa_1..5 do CSV S-531) importava sem gabarito. Fora de
1..5, bool ou alternativa vazia segue sem gabarito (Curadoria,
nunca inventa nem descarta a questao)."""
import sys
import types
import unittest
from unittest import mock

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", gemini_model_fast="",
        anthropic_api_key="", anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services import ai_extract  # noqa: E402
from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema aqui."
OPCOES = {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
          "E": "cinco"}


def _q(resposta, opcoes=None):
    return _merge([{"questions": [{
        "number": 1, "statement": ENUNCIADO,
        "options": opcoes or OPCOES, "answer": resposta}]}])


class TestS790(unittest.TestCase):
    def test_numero_eh_posicao_da_alternativa(self):
        for resposta, letra in ((1, "A"), (2, "B"), ("3", "C"),
                                (5, "E")):
            r = _q(resposta)
            self.assertEqual(r["found"], 1, resposta)
            self.assertEqual(r["questions"][0]["correct"], letra,
                             resposta)

    def test_answer_key_numerico(self):
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO, "options": OPCOES,
            "answer": None}], "answer_key": {"1": 2}}])
        self.assertEqual(r["questions"][0]["correct"], "B")
        with mock.patch.object(
                ai_extract, "_call",
                return_value={"answer_key": {"1": 2, "2": "3"}}):
            self.assertEqual(
                ai_extract.extract_answer_key("gabarito da prova"),
                {1: "B", 2: "C"})

    def test_invalido_segue_sem_gabarito(self):
        for resposta in (0, 6, True, "0", "6"):
            r = _q(resposta)
            self.assertEqual(r["found"], 1, resposta)
            self.assertIsNone(r["questions"][0]["correct"],
                              resposta)
        # posicao de alternativa vazia nao prova gabarito
        r = _q(5, {"A": "um", "B": "dois"})
        self.assertIsNone(r["questions"][0]["correct"])


if __name__ == "__main__":
    unittest.main()
