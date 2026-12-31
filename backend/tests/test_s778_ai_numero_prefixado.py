"""S-778: numero da IA com prefixo ("Q12", "Questao 12",
"12.") ou chave do answer_key prefixada ("Q12") nao casava:
a questao renumerava para a posicao no lote e o gabarito do
quadro se perdia. O extract_answer_key ja extraia os digitos
da chave; o _merge nao. Numero sem digito segue na posicao."""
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


def _questao(numero, chave):
    return _merge([{"questions": [{
        "number": numero, "statement": ENUNCIADO,
        "options": ALTERNATIVAS, "answer": None}],
        "answer_key": {chave: "B"}}])


class TestS778(unittest.TestCase):
    def test_numero_prefixado_casa_com_quadro(self):
        for numero in ("Q12", "Questão 12", "12.", "nº 12", "012"):
            r = _questao(numero, "12")
            self.assertEqual(r["questions"][0]["number"], 12, numero)
            self.assertEqual(r["questions"][0]["correct"], "B", numero)

    def test_chave_prefixada_casa_com_numero(self):
        for chave in ("Q12", "questao_12", "Questão 12"):
            r = _questao("12", chave)
            self.assertEqual(r["questions"][0]["number"], 12, chave)
            self.assertEqual(r["questions"][0]["correct"], "B", chave)

    def test_sem_digito_segue_posicao_sem_gabarito(self):
        r = _merge([{"questions": [{
            "number": "sem numero", "statement": ENUNCIADO,
            "options": ALTERNATIVAS, "answer": None}]}])
        self.assertEqual(r["questions"][0]["number"], 1)
        self.assertIsNone(r["questions"][0]["correct"])


if __name__ == "__main__":
    unittest.main()
