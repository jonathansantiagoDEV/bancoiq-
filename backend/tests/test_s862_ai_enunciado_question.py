"""S-862: enunciado da IA em "question" (schema em ingles, ja
aceito como coluna do CSV) ou "enunciado_da_questao" (idem,
S-814) descartava a questao inteira (found=0). "statement"
manda sobre os dois."""
import sys
import types
import unittest

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", gemini_model_fast="",
        anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema aqui."
OPCOES = {"A": "um", "B": "dois", "C": "tres", "D": "quatro",
          "E": "cinco"}


class TestS862(unittest.TestCase):
    def test_campos_de_enunciado(self):
        for campo in ("question", "enunciado_da_questao"):
            r = _merge([{"questions": [{
                "number": 1, campo: ENUNCIADO,
                "options": OPCOES, "answer": "B"}]}])
            self.assertEqual(r["found"], 1, campo)
            self.assertEqual(r["questions"][0]["statement"],
                             ENUNCIADO, campo)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             campo)

    def test_statement_manda(self):
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO,
            "question": "Outro enunciado qualquer aqui tambem.",
            "options": OPCOES, "answer": "B"}]}])
        self.assertEqual(r["questions"][0]["statement"], ENUNCIADO)


if __name__ == "__main__":
    unittest.main()
