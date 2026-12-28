"""S-370b (4o achado da rodada): TXT em UTF-16 SEM BOM importado
virava lixo com NUL entre cada letra (utf-8-sig "decodifica"
os bytes com NUL) e 0 questoes eram achadas. Com BOM ja
funcionava. UTF-8/cp1252 nao podem regredir."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion import extract_text
from app.services.parsing import parse_questions

_TEXTO = ("QUESTÃO 1\nQual é a capital do Brasil, cidade sede do "
          "governo federal?\nA) Rio de Janeiro\nB) Brasília\n"
          "C) São Paulo\nD) Salvador\nE) Recife\nGabarito: B\n")


def _extrai(data, nome="prova.txt"):
    p = Path(tempfile.mkdtemp()) / nome
    p.write_bytes(data)
    return extract_text(p, Path(nome).suffix)


def test_utf16le_e_be_sem_bom():
    for enc in ("utf-16le", "utf-16be"):
        t = _extrai(_TEXTO.encode(enc))
        assert "\x00" not in t, (enc, t[:80])
        r = parse_questions(t)
        assert r["found"] == 1, (enc, r)
        assert r["questions"][0]["correct"] == "B", (enc, r)
        assert "Brasília" in r["questions"][0]["options"]["B"], (enc, r)


def test_utf16_com_bom_utf8_cp1252_regressao():
    for enc in ("utf-16", "utf-8", "cp1252"):
        r = parse_questions(_extrai(_TEXTO.encode(enc)))
        assert r["found"] == 1 and r["questions"][0]["correct"] == "B", enc


def test_csv_utf16le_sem_bom():
    csv = ("questao;enunciado;a;b;c;d;e;gabarito\n"
           "1;Qual e a capital do Brasil sede do governo?;"
           "Rio;Brasilia;Sao Paulo;Salvador;Recife;B\n")
    t = _extrai(csv.encode("utf-16le"), "prova.csv")
    assert "\x00" not in t and "Brasilia" in t, t[:120]
