"""S-176 leve L19 (auditoria 2026-12-23): comentario/gabarito na secao errada.

parsing.py: a secao de comentarios ligava so a primeira cadeia de
questoes (chave (0, numero)); arquivo com duas secoes que recomecam
em 1 e duas secoes de comentarios perdia a segunda e podia colar o
comentario da primeira secao na segunda. Correcao: parear secoes de
comentarios com as cadeias na ordem (intercalada = cadeia anterior;
no fim = ordem das cadeias sem comentario); ambiguo nao inventa
gabarito (vai para a Curadoria).

pdf_layout.py: numero duplicado sobrescrevia by_number (resolucao
colava na ultima questao com aquele numero) e answer_of deduzia
gabarito de verdicts parciais ("assinale a incorreta" com analise
incompleta virava a letra errada). Correcao: numero duplicado e
ambiguo (nao cola), deducao so com verdict de todas as alternativas.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.parsing import parse_questions  # noqa: E402
from app.services import pdf_layout  # noqa: E402


def _secao(rotulo, gabaritos):
    linhas = []
    for i in (1, 2, 3):
        linhas += [
            f"QUESTÃO {i}.",
            f"Enunciado {rotulo} numero {i} sobre o tema estudado aqui?",
            "A) primeira opcao do enunciado",
            "B) segunda opcao do enunciado",
            "C) terceira opcao do enunciado",
            "D) quarta opcao do enunciado",
        ]
    return linhas


def _comentarios(rotulo, gabaritos):
    linhas = []
    for i, g in enumerate(gabaritos, start=1):
        linhas += [
            f"QUESTÃO {i}.",
            f"Gabarito: {g}. Comentario {rotulo} da questao {i} explicando o tema.",
        ]
    return linhas


def test_duas_secoes_comentarios_no_fim_pareiam_na_ordem():
    texto = "\n".join(
        _secao("alfa", "ABC") + _secao("beta", "CBA")
        + _comentarios("alfa", "ABC") + _comentarios("beta", "CBA"))
    res = parse_questions(texto)
    qs = res["questions"]
    assert len(qs) == 6, qs
    alfa, beta = qs[:3], qs[3:]
    assert [q["correct"] for q in alfa] == ["A", "B", "C"], alfa
    assert [q["correct"] for q in beta] == ["C", "B", "A"], beta
    assert all("alfa" in q["explanation"] for q in alfa), alfa
    assert all("beta" in q["explanation"] for q in beta), beta


def test_comentario_intercalado_liga_na_secao_anterior():
    texto = "\n".join(
        _secao("alfa", "ABC") + _comentarios("alfa", "ABC")
        + _secao("beta", "CBA") + _comentarios("beta", "CBA"))
    qs = parse_questions(texto)["questions"]
    assert len(qs) == 6, qs
    assert [q["correct"] for q in qs[:3]] == ["A", "B", "C"], qs
    assert [q["correct"] for q in qs[3:]] == ["C", "B", "A"], qs


def test_uma_secao_comentarios_duas_secoes_questoes_nao_inventa():
    # Uma unica secao de comentarios para duas secoes com os mesmos
    # numeros: nao da para saber de qual secao ela e. Sem gabarito
    # inventado: as questoes aguardam na Curadoria.
    texto = "\n".join(
        _secao("alfa", "ABC") + _secao("beta", "CBA")
        + _comentarios("alfa", "ABC"))
    qs = parse_questions(texto)["questions"]
    assert len(qs) == 6, qs
    assert all(q["correct"] is None for q in qs), qs


def test_answer_of_verdict_parcial_nao_deduz():
    # Analise incompleta (faltam D/E): "unica incorreta" pode ser
    # artefato do corte, nao gabarito.
    parcial = ["(A) Correta. texto", "(B) Correta. texto", "(C) Incorreta. texto"]
    assert pdf_layout._answer_of(parcial, "Assinale a incorreta.", 5) is None
    parcial2 = ["(A) Correta. texto"]
    assert pdf_layout._answer_of(parcial2, "Assinale a correta.", 5) is None


def test_answer_of_verdict_completo_deduz():
    completa = ["(A) Correta. t", "(B) Correta. t", "(C) Incorreta. t",
                "(D) Correta. t", "(E) Correta. t"]
    assert pdf_layout._answer_of(completa, "Assinale a incorreta.", 5) == "C"
    completa2 = ["(A) Incorreta. t", "(B) Correta. t", "(C) Incorreta. t",
                 "(D) Incorreta. t", "(E) Incorreta. t"]
    assert pdf_layout._answer_of(completa2, "Assinale a correta.", 5) == "B"


if __name__ == "__main__":
    test_duas_secoes_comentarios_no_fim_pareiam_na_ordem()
    test_comentario_intercalado_liga_na_secao_anterior()
    test_uma_secao_comentarios_duas_secoes_questoes_nao_inventa()
    test_answer_of_verdict_parcial_nao_deduz()
    test_answer_of_verdict_completo_deduz()
    print("s176 ok")
