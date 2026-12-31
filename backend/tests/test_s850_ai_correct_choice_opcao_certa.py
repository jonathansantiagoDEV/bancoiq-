"""S-850: gabarito da IA em "correct_choice" (schema em
ingles, como "choices" S-838 e o "correct_option" ja aceito)
ou "opcao_certa" (o "certa" ja vale em resposta_certa/
alternativa_certa e o "opcao_correta" ja valia) importava a
questao sem o gabarito que a IA copiou. "answer" manda."""
import sys
import types
import unittest

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", gemini_model="",
        gemini_model_fast="", anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema aqui."
OPCOES = {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
          "E": "cinco"}


class TestS850(unittest.TestCase):
    def test_campos_de_gabarito(self):
        for campo in ("correct_choice", "opcao_certa"):
            r = _merge([{"questions": [{
                "number": 1, "statement": ENUNCIADO,
                "options": OPCOES, campo: "B"}]}])
            self.assertEqual(r["found"], 1, campo)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             campo)

    def test_answer_manda(self):
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO,
            "options": OPCOES, "answer": "A",
            "correct_choice": "B"}]}])
        self.assertEqual(r["questions"][0]["correct"], "A")


if __name__ == "__main__":
    unittest.main()
