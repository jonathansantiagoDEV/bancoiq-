"""S-838: alternativas da IA em "choices" (schema em ingles,
ja aceito como coluna de alternativas juntas do CSV e com
"choice_a..e" no S-825), em dict ou lista ordenada, descartava
a questao inteira (found=0), embora "options"/"alternativas"/
"opcoes" ja valessem (S-765). "options" manda sobre "choices"."""
import sys
import types
import unittest

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", anthropic_api_key="",
        gemini_model="", gemini_model_fast="",
        anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema aqui."
OPCOES = {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
          "E": "cinco"}


class TestS838(unittest.TestCase):
    def test_choices_dict_e_lista(self):
        for valor in (OPCOES, ["um", "dois", "tres", "quatro",
                                "cinco"]):
            r = _merge([{"questions": [{
                "number": 1, "statement": ENUNCIADO,
                "choices": valor, "answer": "B"}]}])
            self.assertEqual(r["found"], 1, valor)
            self.assertEqual(r["questions"][0]["options"], OPCOES,
                             valor)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             valor)

    def test_options_manda_sobre_choices(self):
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO,
            "options": OPCOES,
            "choices": {"A": "x", "B": "y", "C": "z"},
            "answer": "B"}]}])
        self.assertEqual(r["questions"][0]["options"], OPCOES)


if __name__ == "__main__":
    unittest.main()
