"""S-307: alternativa minuscula b)/c) fundia na anterior (islower)
quando o gate era furado (marcador sem espaco ou <5 marcadores),
deslocando letras/gabarito ou descartando a questao. Prosa com
alinea b) de continuacao segue fundindo (S-275)."""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
import fitz
from app.services import pdf_layout as pl

def _pdf(questoes):
    doc = fitz.open(); page = doc.new_page(); y = 60
    for head, opts in questoes:
        page.insert_text((50, y), head, fontsize=11); y += 28
        for o in opts:
            page.insert_text((90, y), o, fontsize=11); y += 24
        y += 16
    p = Path(tempfile.mktemp(suffix=".pdf")); doc.save(p); doc.close(); return p

H = "Enunciado da questao um com texto longo o bastante para valer aqui."

def test_minusculas_sem_espaco_nao_fundem():
    p = _pdf([(H, ["a)primeira opcao", "b)segunda opcao", "c)terceira opcao",
                   "d)quarta opcao", "e)quinta opcao"])])
    r = pl.parse_layout_pdf(p)
    assert r["found"] == 1, r
    assert [r["questions"][0]["options"][k] for k in "ABCDE"] == [
        "primeira opcao", "segunda opcao", "terceira opcao",
        "quarta opcao", "quinta opcao"]

def test_c_minusculo_nao_desloca():
    p = _pdf([(H, ["Primeira opcao", "Segunda opcao", "c) terceira opcao",
                   "Quarta opcao", "Quinta opcao"])])
    q = pl.parse_layout_pdf(p)["questions"][0]
    assert q["options"]["C"] == "terceira opcao", q
    assert q["options"]["E"] == "Quinta opcao", q

def test_alinea_b_continuacao_segue_fundindo():
    p = _pdf([(H, ["Conforme a alinea", "b) do inciso I, o direito e garantido",
                   "Segunda opcao", "Terceira opcao", "Quarta opcao",
                   "Quinta opcao"])])
    q = pl.parse_layout_pdf(p)["questions"][0]
    assert q["options"]["A"] == "Conforme a alinea b) do inciso I, o direito e garantido", q
    assert q["options"]["E"] == "Quinta opcao", q
