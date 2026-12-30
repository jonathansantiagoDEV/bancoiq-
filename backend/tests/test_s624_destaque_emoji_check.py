"""S-624: destaque com emoji ✅ na alternativa correta (material
copiado de chat/site: "B) ✅ texto", "B) texto ✅" e "✅ B) texto")
nao era reconhecido -- o gabarito era perdido e, no prefixo antes
do marcador, a alternativa B sumia grudada na A, embora ✓/✔/☑ ja
valessem como destaque unico. Destaque em varias alternativas
segue sendo formatacao, nao gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(opts):
    return parse_questions(f"1. {_ENUN}\n{opts}")["questions"][0]


def test_emoji_check_destaque_unico_vira_gabarito():
    for opts in (_OPTS.replace("B) segunda", "B) ✅ segunda"),
                 _OPTS.replace("B) segunda opcao", "B) segunda opcao ✅"),
                 _OPTS.replace("B) segunda", "✅ B) segunda")):
        q = _questao(opts)
        assert q["correct"] == "B", opts
        assert q["options"]["A"] == "primeira opcao", opts
        assert q["options"]["B"] == "segunda opcao", opts


def test_emoji_check_em_varias_nao_inventa_gabarito():
    opts = _OPTS.replace("A) primeira", "A) ✅ primeira") \
                .replace("B) segunda", "B) ✅ segunda")
    assert _questao(opts)["correct"] is None


if __name__ == "__main__":
    test_emoji_check_destaque_unico_vira_gabarito()
    test_emoji_check_em_varias_nao_inventa_gabarito()
    print("S-624 OK")
