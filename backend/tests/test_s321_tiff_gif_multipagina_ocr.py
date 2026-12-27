"""S-321: TIFF/GIF multipagina so fazia OCR da 1a pagina/frame;
o resto do documento sumia em silencio na importacao. Correcao:
OCR de todas as paginas/frames (com teto), juntando o texto.
OCR real nao roda no teste: ocr_image e substituido por marcador
da pagina (cor media), provando que cada frame e visitado.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from app.services import ingestion


def _fake_ocr(img):
    px = img.convert("RGB").getpixel((2, 2))
    return f"pagina-{px[0]}"


def _multipagina(suffix, cores):
    caminho = Path(tempfile.mkdtemp()) / f"doc{suffix}"
    frames = [Image.new("RGB", (40, 40), (c, c, c)) for c in cores]
    frames[0].save(caminho, save_all=True, append_images=frames[1:])
    return caminho


def test_tiff_multipagina_ocr_todas(monkeypatch=None):
    original = ingestion.ocr_image
    ingestion.ocr_image = _fake_ocr
    try:
        texto = ingestion.extract_text(
            _multipagina(".tiff", (10, 120, 230)), ".tiff")
    finally:
        ingestion.ocr_image = original
    assert "pagina-10" in texto, texto
    assert "pagina-120" in texto, texto
    assert "pagina-230" in texto, texto


def test_gif_multiframe_ocr_todos():
    original = ingestion.ocr_image
    ingestion.ocr_image = _fake_ocr
    try:
        texto = ingestion.extract_text(
            _multipagina(".gif", (30, 200)), ".gif")
    finally:
        ingestion.ocr_image = original
    assert "pagina-30" in texto, texto
    assert "pagina-200" in texto, texto


def test_imagem_unica_segue_igual():
    original = ingestion.ocr_image
    ingestion.ocr_image = _fake_ocr
    try:
        caminho = Path(tempfile.mkdtemp()) / "foto.png"
        Image.new("RGB", (40, 40), (77, 77, 77)).save(caminho)
        texto = ingestion.extract_text(caminho, ".png")
    finally:
        ingestion.ocr_image = original
    assert texto == "pagina-77", texto
