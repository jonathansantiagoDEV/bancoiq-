"""Decide como ler as questões de um arquivo: leitor automático (grátis) e,
se ele não der conta e houver chave configurada, leitura por IA."""
from pathlib import Path

from ..config import settings
from . import ai_extract
from .ingestion import IMAGE_SUFFIXES, image_for_ai, pdf_page_images, scanned_pdf_pages
from .parsing import parse_questions

MAX_AI_PAGES = 60


def _good(parsed: dict) -> bool:
    found = parsed["found"]
    return found > 0 and parsed["with_answer"] >= 0.8 * found


def _better(a: dict, b: dict) -> bool:
    return (a["with_answer"], a["found"]) > (b["with_answer"], b["found"])


def extract_questions(text: str, path: Path | None, suffix: str) -> tuple[dict, str, str]:
    """Retorna (resultado, método, aviso)."""
    suffix = (suffix or "").lower()
    heur = parse_questions(text or "")
    mode = (settings.ai_mode or "auto").lower()
    if mode == "never" or not ai_extract.available():
        return heur, "leitor automático", ""
    is_image = suffix in IMAGE_SUFFIXES
    if mode == "auto" and _good(heur) and not is_image:
        return heur, "leitor automático", ""
    has_file = bool(path and Path(path).exists())
    try:
        if is_image and has_file:
            ai = ai_extract.extract_from_images([image_for_ai(Path(path))])
        elif suffix == ".pdf" and has_file:
            scanned = scanned_pdf_pages(Path(path))
            import fitz
            total = len(fitz.open(path))
            if scanned and len(scanned) >= total / 2:
                pages = list(range(min(total, MAX_AI_PAGES)))
                ai = ai_extract.extract_from_images(pdf_page_images(Path(path), pages))
            else:
                ai = ai_extract.extract_from_text(text)
        else:
            ai = ai_extract.extract_from_text(text)
    except Exception as exc:
        return heur, "leitor automático", f"A leitura por IA falhou ({exc}); usei o leitor automático."
    if _better(ai, heur) or (mode == "always" and ai["found"]):
        return ai, "IA (" + ("Gemini" if ai_extract.provider() == "gemini" else "Claude") + ")", ""
    return heur, "leitor automático", ""
