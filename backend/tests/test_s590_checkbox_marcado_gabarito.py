"""S-590: alternativa com a caixinha MARCADA antes da letra
("- [x] B) ...", "☑ B) ...", "(x) B) ...", "✓ B) ..." -- prova
respondida/comentada em markdown ou formulario) nao era
reconhecida: a alternativa sumia grudada na anterior (B vazia,
vai para a Curadoria) e a marca era perdida, embora a caixinha
vazia ja fosse so formatacao (S-445) e o destaque "B) ✓ texto"
ja fosse gabarito quando unico (S-355). Marcada unica e o
gabarito destacado; duas marcadas e ambiguo e fica sem
gabarito (Curadoria), nunca escolhe uma. Gabarito explicito
do arquivo continua mandando sobre a marca."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s590.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_TEXTOS = ("primeira opcao", "segunda opcao", "terceira opcao",
           "quarta opcao", "quinta opcao")


def _questao(marcadas, tail=""):
    linhas = [f"1. {_ENUN}"]
    for letra, texto in zip("ABCDE", _TEXTOS):
        marca = "- [x] " if letra in marcadas else "- [ ] "
        linhas.append(f"{marca}{letra}) {texto}")
    if tail:
        linhas.append(tail)
    r = parse_questions("\n".join(linhas))
    assert r["found"] == 1, r
    return r["questions"][0]


def test_checkbox_marcado_unico_e_gabarito():
    q = _questao({"B"})
    assert q["correct"] == "B"
    assert q["options"] == dict(zip("ABCDE", _TEXTOS))
    for linha_b in ("☑ B) segunda opcao", "(x) B) segunda opcao",
                    "✓ B) segunda opcao", "[X] B) segunda opcao"):
        opts = ("☐ A) primeira opcao\n" + linha_b +
                "\n☐ C) terceira opcao\n☐ D) quarta opcao\n"
                "☐ E) quinta opcao")
        r = parse_questions(f"1. {_ENUN}\n{opts}")
        q = r["questions"][0]
        assert q["correct"] == "B", linha_b
        assert q["options"] == dict(zip("ABCDE", _TEXTOS)), linha_b


def test_dois_marcados_sem_gabarito_e_explicito_manda():
    q = _questao({"B", "C"})
    assert q["correct"] is None
    assert q["options"] == dict(zip("ABCDE", _TEXTOS))
    assert _questao({"B"}, "Gabarito: C")["correct"] == "C"
    assert _questao(set())["correct"] is None


if __name__ == "__main__":
    test_checkbox_marcado_unico_e_gabarito()
    test_dois_marcados_sem_gabarito_e_explicito_manda()
    print("S-590 OK")
