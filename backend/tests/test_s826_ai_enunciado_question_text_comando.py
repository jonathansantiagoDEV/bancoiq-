"""S-826: enunciado da IA em "question_text" (schema em ingles,
ja aceito como coluna do CSV S-814) ou "comando" (ja aceito no
CSV S-803) descartava a questao inteira (found=0), embora
"enunciado"/"pergunta" ja valessem (S-765). "statement" manda;
"texto" sozinho segue fora (pode ser so o texto-base)."""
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


class TestS826(unittest.TestCase):
    def test_question_text_e_comando(self):
        for campo in ("question_text", "comando"):
            r = _merge([{"questions": [{
                "number": 1, campo: ENUNCIADO,
                "options": OPCOES, "answer": "B"}]}])
            self.assertEqual(r["found"], 1, campo)
            self.assertEqual(r["questions"][0]["statement"],
                             ENUNCIADO, campo)
            self.assertEqual(r["questions"][0]["correct"], "B",
                             campo)

    def test_statement_manda_e_texto_sozinho_nao(self):
        r = _merge([{"questions": [{
            "number": 1, "statement": ENUNCIADO,
            "question_text": "Outro enunciado qualquer aqui.",
            "options": OPCOES, "answer": "B"}]}])
        self.assertEqual(r["questions"][0]["statement"], ENUNCIADO)
        r = _merge([{"questions": [{
            "number": 1, "texto": ENUNCIADO,
            "options": OPCOES, "answer": "B"}]}])
        self.assertEqual(r["found"], 0)


if __name__ == "__main__":
    unittest.main()
