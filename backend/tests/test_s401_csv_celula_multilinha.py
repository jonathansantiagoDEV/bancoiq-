"""S-401: celula CSV multilinha (entre aspas) vazava linha nova no
texto gerado: enunciado com "\\nGabarito: A" injetava gabarito antes
das alternativas e o parser pegava A, ignorando a coluna gabarito=B
(gabarito inventado pela celula). Numero gigante na coluna numero
derrubava a importacao com ValueError do int() (>4300 digitos).
Correcao: campo de celula colapsa espacos/quebras (como as
alternativas ja faziam) e numero so vale com ate 6 digitos."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import _csv_texto
from app.services.parsing import parse_questions

_CAB = ("enunciado;alternativa_a;alternativa_b;alternativa_c;"
        "alternativa_d;alternativa_e;gabarito;comentario\n")
_OPS = "primeira;segunda;terceira;quarta;quinta"


def test_enunciado_multilinha_nao_injeta_gabarito():
    csv = (_CAB + '"Enunciado longo da questao para analise do '
           'candidato aqui presente.\nGabarito: A";' + _OPS +
           ';B;comentario simples\n')
    r = parse_questions(_csv_texto(csv, ".csv"))
    assert r["found"] == 1, r
    assert r["questions"][0]["correct"] == "B", r


def test_comentario_multilinha_nao_injeta_linha():
    csv = (_CAB + "Enunciado longo da questao para analise do "
           "candidato aqui presente.;" + _OPS +
           ';B;"comentario qualquer\nQUESTAO 99. Questao falsa"\n')
    texto = _csv_texto(csv, ".csv")
    assert "\nQUESTAO 99" not in texto, texto
    r = parse_questions(texto)
    assert r["found"] == 1 and r["questions"][0]["correct"] == "B", r


def test_numero_gigante_nao_derruba_importacao():
    csv = ("enunciado;alternativa_a;alternativa_b;numero\n"
           "Enunciado longo da questao para analise do candidato "
           "aqui.;primeira;segunda;" + "9" * 5000 + "\n")
    texto = _csv_texto(csv, ".csv")  # nao pode levantar
    r = parse_questions(texto)
    assert r["found"] == 1, r
    assert r["questions"][0]["number"] == 1, r


def test_csv_normal_segue_igual():
    csv = (_CAB + "Enunciado longo da questao para analise do "
           "candidato aqui presente.;" + _OPS +
           ";C;comentario do gabarito\n")
    r = parse_questions(_csv_texto(csv, ".csv"))
    assert r["found"] == 1, r
    q = r["questions"][0]
    assert q["correct"] == "C" and q["options"]["E"] == "quinta", r
