"""S-765: desvio de schema da IA com chaves em portugues
("enunciado"/"alternativas", "pergunta"/"opcoes") descartava
a questao inteira no _merge, embora as chaves PT de gabarito
("gabarito"/"resposta_correta", S-689) e as colunas PT do CSV
("enunciado"/"alternativas") ja valessem. Schema em ingles
manda quando os dois vem."""
import sys
import types
import unittest

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", anthropic_api_key="", gemini_model="",
        gemini_model_fast="", anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre o tema apresentado."
ALTERNATIVAS = {"A": "um", "B": "dois", "C": "tres",
                "D": "quatro", "E": "cinco"}


class TestS765(unittest.TestCase):
    def test_enunciado_alternativas(self):
        r = _merge([{"questions": [{
            "number": "1", "enunciado": ENUNCIADO,
            "alternativas": ALTERNATIVAS, "gabarito": "B"}]}])
        self.assertEqual(r["found"], 1)
        self.assertEqual(r["questions"][0]["statement"], ENUNCIADO)
        self.assertEqual(r["questions"][0]["options"], ALTERNATIVAS)
        self.assertEqual(r["questions"][0]["correct"], "B")

    def test_pergunta_opcoes_lista(self):
        r = _merge([{"questions": [{
            "number": "1", "pergunta": ENUNCIADO,
            "opcoes": ["um", "dois", "tres", "quatro", "cinco"],
            "resposta": "C"}]}])
        self.assertEqual(r["found"], 1)
        self.assertEqual(r["questions"][0]["options"], ALTERNATIVAS)
        self.assertEqual(r["questions"][0]["correct"], "C")

    def test_ingles_manda(self):
        r = _merge([{"questions": [{
            "number": "1", "statement": ENUNCIADO,
            "enunciado": "Outro enunciado qualquer bem diferente.",
            "options": ALTERNATIVAS,
            "alternativas": {"A": "x", "B": "y"},
            "answer": "B"}]}])
        self.assertEqual(r["questions"][0]["statement"], ENUNCIADO)
        self.assertEqual(r["questions"][0]["options"], ALTERNATIVAS)


if __name__ == "__main__":
    unittest.main()
