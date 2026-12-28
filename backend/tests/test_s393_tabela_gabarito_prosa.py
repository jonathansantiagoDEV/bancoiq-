"""S-393: tabela de gabarito sem titulo acompanhada de prosa
(antes, depois ou entre as linhas) vazava grudada na alternativa
E da ultima questao e, nas formas em colunas/vertical interrompida,
o gabarito nem era aplicado. Tabela que nao cobre a maioria das
questoes com prosa em volta continua nao sendo gabarito (S-325)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _base(n=6):
    return "".join(
        f"QUESTÃO {i}\nEnunciado da questao {i} sobre o tema "
        f"proposto para analise.\n{_OPTS}\n" for i in range(1, n + 1))


def _confere(r):
    assert r["found"] == 6, r
    assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r
    assert r["questions"][-1]["options"]["E"] == "quinta alternativa", r


def test_prosa_depois_da_tabela_densa():
    _confere(parse_questions(
        _base() + "\n1-B 2-C 3-D 4-A 5-E 6-B\n"
        "Fonte: edital publicado no diario oficial do estado.\n"))


def test_prosa_antes_da_tabela_densa():
    _confere(parse_questions(
        _base() + "\nConfira abaixo as respostas oficiais da "
        "prova aplicada.\n1-B 2-C 3-D 4-A 5-E 6-B\n"))


def test_prosa_antes_do_titulo_gabarito():
    _confere(parse_questions(
        _base() + "\nConfira abaixo as respostas oficiais da "
        "prova aplicada no certame.\nGABARITO\n"
        "1-B 2-C 3-D 4-A 5-E 6-B\n"))


def test_prosa_entre_linhas_verticais():
    _confere(parse_questions(
        _base() + "\n1 - B\n2 - C\n3 - D\n"
        "Observacao sobre a prova aplicada.\n"
        "4 - A\n5 - E\n6 - B\n"))


def test_prosa_depois_das_colunas():
    _confere(parse_questions(
        _base() + "\nQuestão 1 2 3 4 5 6\nGabarito B C D A E B\n"
        "Fonte oficial do certame publicado.\n"))


def test_associacao_curta_com_prosa_nao_vira_gabarito():
    # pares de associacao cobrindo minoria das questoes + prosa:
    # nao aplica gabarito inventado (a E pode manter o texto, o
    # que nao pode e inventar correct)
    texto = _base().replace(
        "E) quinta alternativa\n",
        "E) quinta alternativa\nGabarito: B\n")
    texto += "\n1-A 2-B\nTexto explicativo qualquer do material.\n"
    r = parse_questions(texto)
    assert r["found"] == 6, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 6, r
