"""S-445: alternativa com caixinha de marcar antes da letra
("☐ A) ...", "○ B) ...", "( ) C) ...", "- [ ] D) ..." — prova
de formulario/Word/PDF) nao era reconhecida: a prova inteira
voltava found=0. A caixinha e so marcador de formatacao, como
o bullet "• A)" que o normalize ja tira. Caixinha sem letra de
alternativa depois nao vira alternativa."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("primeira opcao", "segunda opcao", "terceira opcao",
         "quarta opcao", "quinta opcao")


def _prova(marca):
    questoes = []
    for n, gab in ((1, "B"), (2, "C")):
        linhas = [f"{n}. Assinale a alternativa correta sobre o "
                  "tema apresentado no enunciado."]
        linhas += [f"{marca} {letra}) {texto}"
                   for letra, texto in zip("ABCDE", _OPTS)]
        linhas.append(f"Gabarito: {gab}")
        questoes.append("\n".join(linhas))
    return "\n\n".join(questoes)


def test_checkbox_antes_da_letra_acha_as_questoes():
    for marca in ("☐", "□", "○", "◯", "( )", "[ ]", "- [ ]"):
        r = parse_questions(_prova(marca))
        assert r["found"] == 2, (marca, r)
        assert [q["correct"] for q in r["questions"]] == ["B", "C"], marca
        assert r["questions"][0]["options"]["E"] == "quinta opcao", marca
        assert "☐" not in r["questions"][0]["options"]["A"], marca


def test_caixinha_sem_letra_nao_inventa_alternativa():
    texto = ("1. Assinale a alternativa correta sobre o tema "
             "apresentado no enunciado.\n"
             "☐ primeira opcao\n☐ segunda opcao\n"
             "☐ terceira opcao\n☐ quarta opcao\n")
    assert parse_questions(texto)["found"] == 0
