"""S-777: gabarito Certo/Errado da IA por extenso fora do
CERTO/ERRADO ("VERDADEIRO"/"FALSO"/"CORRETO"/"INCORRETO",
sinonimos ja aceitos no texto, S-371) ou com ponto final
("Certo.") descartava a questao inteira no _merge; no
extract_answer_key a palavra crua nunca casava no apply_key.
Sem gabarito segue sem gabarito (nunca inventa)."""
import sys
import types
import unittest
from unittest import mock

sys.modules.setdefault("httpx", types.ModuleType("httpx"))
if "backend.app.config" not in sys.modules:
    _cfg = types.ModuleType("backend.app.config")
    _cfg.settings = types.SimpleNamespace(
        gemini_api_key="", anthropic_api_key="", gemini_model="",
        gemini_model_fast="", anthropic_model="")
    sys.modules["backend.app.config"] = _cfg

from backend.app.services import ai_extract  # noqa: E402
from backend.app.services.ai_extract import _merge  # noqa: E402

ENUNCIADO = "Julgue o item a seguir sobre o tema apresentado."


def _ce(resposta, opcoes=None):
    return _merge([{"questions": [{
        "number": "1", "statement": ENUNCIADO,
        "options": opcoes or {}, "answer": resposta}]}])


class TestS777(unittest.TestCase):
    def test_extenso_sem_alternativas(self):
        for resposta, letra in (("VERDADEIRO", "A"), ("FALSO", "B"),
                                ("CORRETO", "A"), ("INCORRETO", "B"),
                                ("Certo.", "A"), ("Errado.", "B")):
            r = _ce(resposta)
            self.assertEqual(r["found"], 1, resposta)
            self.assertEqual(r["questions"][0]["correct"], letra,
                             resposta)
            self.assertEqual(r["questions"][0]["options"]["A"],
                             "Certo", resposta)

    def test_extenso_com_ab_certo_errado(self):
        r = _ce("VERDADEIRO", {"A": "Certo", "B": "Errado"})
        self.assertEqual(r["questions"][0]["correct"], "A")

    def test_answer_key_extenso(self):
        r = _merge([{"questions": [{
            "number": "1", "statement": ENUNCIADO, "options": {},
            "answer": None}], "answer_key": {"1": "FALSO"}}])
        self.assertEqual(r["found"], 1)
        self.assertEqual(r["questions"][0]["correct"], "B")

    def test_extract_answer_key_normaliza(self):
        with mock.patch.object(
                ai_extract, "_call",
                return_value={"answer_key": {"1": "VERDADEIRO",
                                             "2": "Falso."}}):
            self.assertEqual(
                ai_extract.extract_answer_key("gabarito da prova"),
                {1: "CERTO", 2: "ERRADO"})


if __name__ == "__main__":
    unittest.main()
