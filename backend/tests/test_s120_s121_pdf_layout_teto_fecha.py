"""S-120/S-121 (reauditoria M16/M17): pdf_layout OCR com teto de
pixels (mesma classe S-062) e fitz.open sempre fechado na importacao.

Roda: python tests/test_s120_s121_pdf_layout_teto_fecha.py
"""
import io
import os
import sys
import types
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import fitz  # noqa: E402
from PIL import Image  # noqa: E402

from app.services import ingestion, pdf_layout  # noqa: E402

_png = io.BytesIO()
Image.new("L", (8, 8), 255).save(_png, "PNG")
PNG = _png.getvalue()


class FakePix:
    def tobytes(self, fmt):
        return PNG


class FakeRect:
    def __init__(self, w, h):
        self.width, self.height = w, h


class FakePage:
    def __init__(self, w=600, h=800, texto="texto da pagina " * 5):
        self.rect = FakeRect(w, h)
        self._texto = texto
        self.matrizes = []

    def get_pixmap(self, matrix=None, clip=None, colorspace=None):
        self.matrizes.append(matrix)
        return FakePix()

    def get_text(self, kind, sort=False):
        if kind == "blocks":
            return []
        return self._texto


class FakeDoc:
    def __init__(self, pages):
        self._pages = pages
        self.fechou = False

    def __iter__(self):
        return iter(self._pages)

    def __getitem__(self, i):
        return self._pages[i]

    def __len__(self):
        return len(self._pages)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def close(self):
        self.fechou = True


def com_doc_fake(modulo, pages, fn):
    doc = FakeDoc(pages)
    orig = fitz.open
    fitz.open = lambda *a, **k: doc
    try:
        return fn(), doc
    finally:
        fitz.open = orig


# S-121: ingestion fecha o PDF nas tres leituras
_, doc = com_doc_fake(ingestion, [FakePage()], lambda: ingestion.pdf_page_images(Path("x.pdf"), [0]))
assert doc.fechou, "pdf_page_images nao fechou o PDF"
_, doc = com_doc_fake(ingestion, [FakePage()], lambda: ingestion.scanned_pdf_pages(Path("x.pdf")))
assert doc.fechou, "scanned_pdf_pages nao fechou o PDF"
_, doc = com_doc_fake(ingestion, [FakePage()], lambda: ingestion._pdf(Path("x.pdf"), ocr=False))
assert doc.fechou, "_pdf nao fechou o PDF"

# S-121: pdf_layout fecha o PDF
_, doc = com_doc_fake(pdf_layout, [FakePage()], lambda: pdf_layout._blocks(Path("x.pdf")))
assert doc.fechou, "_blocks nao fechou o PDF"
_, doc = com_doc_fake(pdf_layout, [FakePage()], lambda: pdf_layout.parse_layout_pdf(Path("x.pdf")))
assert doc.fechou, "parse_layout_pdf nao fechou o PDF"

# S-120: OCR do layout nao renderiza pagina gigante sem teto
stub = types.ModuleType("pytesseract")
stub.Output = types.SimpleNamespace(DICT="dict")
stub.image_to_data = lambda img, lang=None, config=None, output_type=None: {
    "text": [], "block_num": [], "par_num": [], "line_num": [], "top": []}
sys.modules["pytesseract"] = stub
gigante = FakePage(w=100_000, h=100_000)
pdf_layout._ocr_marks(gigante, "por")
z = gigante.matrizes[0].a
assert (100_000 * z) * (100_000 * z) <= pdf_layout._MAX_PIXELS * 1.000001, \
    f"zoom {z} estoura o teto de pixels"
# pagina normal mantem o zoom de leitura
normal = FakePage()
pdf_layout._ocr_marks(normal, "por")
assert normal.matrizes[0].a == 2.0, "pagina normal perdeu o zoom 2.0"

print("OK S-120/S-121")
