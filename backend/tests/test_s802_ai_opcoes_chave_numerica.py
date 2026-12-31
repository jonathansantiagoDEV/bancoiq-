"""S-802: alternativas da IA em dict de chaves numericas
({"1": "um", ..., "5": "cinco"} ou {"alternativa_1": ...},
a mesma sequencia A..E da lista ordenada S-652 e das colunas
alternativa_1..5 do CSV S-531) descartavam a questao inteira
(found=0). Chave fora de 1..5 nao inventa alternativa e a
chave pelada ("A") continua mandando."""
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


def _q(opcoes):
    return _merge([{"questions": [{
        "number": 1, "statement": ENUNCIADO,
        "options": opcoes, "answer": "B"}]}])


class TestS802(unittest.TestCase):
    def test_chaves_numericas_e_qualificadas(self):
        for opcoes in (
                {"1": "um", "2": "dois", "3": "tres",
                 "4": "quatro", "5": "cinco"},
                {"alternativa_1": "um", "alternativa_2": "dois",
                 "alternativa_3": "tres", "alternativa_4": "quatro",
                 "alternativa_5": "cinco"},
                {"opcao_a": "um", "opcao_b": "dois",
                 "opcao_c": "tres", "opcao_d": "quatro",
                 "opcao_e": "cinco"}):
            r = _q(opcoes)
            self.assertEqual(r["found"], 1, opcoes)
            self.assertEqual(r["questions"][0]["correct"], "B")
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "cinco")

    def test_fora_da_faixa_e_pelada_manda(self):
        r = _q({"6": "seis", "7": "sete"})
        self.assertEqual(r["found"], 0)
        r = _q({"A": "pelada um", "1": "numerica um",
                "B": "dois", "C": "tres", "D": "quatro"})
        self.assertEqual(r["found"], 1)
        self.assertEqual(r["questions"][0]["options"]["A"],
                         "pelada um")


if __name__ == "__main__":
    unittest.main()
