from pathlib import Path
import fitz
from docx import Document
from PIL import Image
import pytesseract

def extract_text(path: Path, suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(path)
        return "\n\n".join(page.get_text("text") for page in doc)
    if suffix == ".docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}:
        try:
            return pytesseract.image_to_string(Image.open(path), lang="por")
        except Exception as exc:
            return f"[OCR indisponível: {exc}]"
    if suffix == ".doc":
        return "[Formato DOC legado: converta para DOCX para extração automática.]"
    raise ValueError("Formato não suportado. Envie PDF, DOCX ou imagem.")
