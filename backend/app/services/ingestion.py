"""Extrai texto de qualquer arquivo de questões.

Formatos: PDF (com texto ou escaneado), DOCX, DOC antigo, ODT, RTF, TXT/MD/CSV,
HTML e imagens (JPG, PNG, WEBP, TIFF, BMP, GIF, HEIC de celular).
PDF escaneado: páginas sem texto passam por OCR automaticamente.
"""
from pathlib import Path
import io
import re
import subprocess
import zipfile

import fitz  # PyMuPDF
from PIL import Image, ImageOps

try:  # fotos .heic/.heif do iPhone
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:  # pragma: no cover
    pass

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif", ".heic", ".heif"}
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".tsv", ".text"}
ALLOWED_SUFFIXES = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".html", ".htm"} | TEXT_SUFFIXES | IMAGE_SUFFIXES

_OCR_LANG: str | None = None


def _ocr_lang() -> str:
    global _OCR_LANG
    if _OCR_LANG is None:
        try:
            import pytesseract
            langs = set(pytesseract.get_languages(config=""))
        except Exception:
            langs = set()
        _OCR_LANG = "por" if "por" in langs else ("eng" if "eng" in langs else "")
    return _OCR_LANG


def prepare_image(img: Image.Image) -> Image.Image:
    """Endireita foto de celular (EXIF), passa para tons de cinza e amplia se for pequena."""
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    img = ImageOps.grayscale(img)
    w, h = img.size
    if max(w, h) < 1800:
        f = 1800 / max(w, h)
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    return ImageOps.autocontrast(img, cutoff=1)


def ocr_image(img: Image.Image) -> str:
    import pytesseract
    lang = _ocr_lang()
    if not lang:
        raise RuntimeError("OCR (Tesseract) não está instalado no servidor.")
    img = prepare_image(img)
    # psm 3 (layout automático) já lida com 1 ou 2 colunas; antes eram até 2 passadas por página
    return pytesseract.image_to_string(img, lang=lang, config="--psm 3")


def image_for_ai(path: Path) -> tuple[bytes, str]:
    """Foto pronta para mandar à IA: endireitada, reduzida para no máx. 2000 px, em JPEG."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    img.thumbnail((2000, 2000))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue(), "image/jpeg"


def pdf_page_images(path: Path, pages: list[int], zoom: float = 1.6) -> list[tuple[bytes, str]]:
    doc = fitz.open(path)
    out = []
    for i in pages:
        pix = doc[i].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        out.append((pix.tobytes("png"), "image/png"))
    return out


def scanned_pdf_pages(path: Path) -> list[int]:
    doc = fitz.open(path)
    return [i for i, p in enumerate(doc) if len(p.get_text("text").strip()) < 40]


def _pdf(path: Path, ocr: bool = True) -> str:
    doc = fitz.open(path)
    parts = []
    for page in doc:
        text = page.get_text("text", sort=True)  # ordem de leitura (ajuda em PDF de 2 colunas)
        if ocr and len(text.strip()) < 40:  # página escaneada (só imagem) -> OCR
            try:
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0))  # ~144 dpi: bem mais rápido, mesma leitura
                text = ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))))
            except Exception:
                pass
        parts.append(text)
    return "\n\n".join(parts)


def _docx(path: Path) -> str:
    """Parágrafos e tabelas na ordem do documento. Se o Word numerou sozinho
    (lista automática 1., 2. / a), b)), recoloca os números/letras no texto."""
    from docx import Document
    doc = Document(path)
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    fmt = _docx_num_formats(doc, W)
    style_num = _docx_style_numbering(doc, W)
    lines: list[str] = []
    q_count: dict[str, int] = {}
    q_list = None  # a primeira lista decimal do documento é a das questões
    opt_count = 0
    for child in doc.element.body.iterchildren():
        if child.tag == W + "p":
            text = "".join(t.text or "" for t in child.iter(W + "t")).strip()
            num_id, lvl = None, 0
            num = child.find(f"{W}pPr/{W}numPr")
            if num is not None:
                nid, il = num.find(W + "numId"), num.find(W + "ilvl")
                num_id = nid.get(W + "val") if nid is not None else None
                lvl = int(il.get(W + "val")) if il is not None else 0
            else:
                st = child.find(f"{W}pPr/{W}pStyle")
                if st is not None and st.get(W + "val") in style_num:
                    num_id, lvl = style_num[st.get(W + "val")]
            if num_id and num_id != "0" and text:
                kind = fmt.get((num_id, lvl), "decimal")
                if re.match(r"^[\(\[]?[A-Ea-e]\s*[\)\]\.]", text) or re.match(r"^\d+\s*[\.\)]", text):
                    pass  # já tem marcador escrito
                elif "letter" in kind.lower() or lvl > 0 or (q_list and num_id != q_list):
                    opt_count += 1
                    if opt_count <= 5:
                        text = f"{'ABCDE'[opt_count - 1]}) {text}"
                elif kind == "decimal":
                    q_list = q_list or num_id
                    q_count[num_id] = q_count.get(num_id, 0) + 1
                    opt_count = 0
                    text = f"QUESTÃO {q_count[num_id]}. {text}"
            lines.append(text)
        elif child.tag == W + "tbl":
            for row in child.iter(W + "tr"):
                cells = [" ".join((t.text or "") for t in c.iter(W + "t")).strip() for c in row.iter(W + "tc")]
                lines.append(" | ".join(c for c in cells if c))
    return "\n".join(lines)


def _docx_num_formats(doc, W) -> dict[tuple[str, int], str]:
    """(numId, nível) -> formato da numeração (decimal, lowerLetter, upperLetter…)."""
    try:
        root = doc.part.numbering_part.element
    except Exception:
        return {}
    abstract = {}
    for an in root.iter(W + "abstractNum"):
        aid = an.get(W + "abstractNumId")
        for lvl in an.iter(W + "lvl"):
            nf = lvl.find(W + "numFmt")
            abstract[(aid, int(lvl.get(W + "ilvl")))] = nf.get(W + "val") if nf is not None else "decimal"
    out = {}
    for num in root.iter(W + "num"):
        nid = num.get(W + "numId")
        ref = num.find(W + "abstractNumId")
        if ref is None:
            continue
        aid = ref.get(W + "val")
        for (a, lvl), f in abstract.items():
            if a == aid:
                out[(nid, lvl)] = f
    return out


def _docx_style_numbering(doc, W) -> dict[str, tuple[str, int]]:
    """Estilos de lista (ex.: "List Number") trazem a numeração no próprio estilo."""
    out = {}
    try:
        styles = list(doc.styles.element.iter(W + "style"))
    except Exception:
        return out
    by_id = {s.get(W + "styleId"): s for s in styles}
    for sid, st in by_id.items():
        cur, seen = st, set()
        while cur is not None and cur.get(W + "styleId") not in seen:
            seen.add(cur.get(W + "styleId"))
            num = cur.find(f"{W}pPr/{W}numPr")
            if num is not None and num.find(W + "numId") is not None:
                il = num.find(W + "ilvl")
                out[sid] = (num.find(W + "numId").get(W + "val"), int(il.get(W + "val")) if il is not None else 0)
                break
            based = cur.find(W + "basedOn")
            cur = by_id.get(based.get(W + "val")) if based is not None else None
    return out


def _doc_legacy(path: Path) -> str:
    try:
        r = subprocess.run(["antiword", "-w", "0", str(path)], capture_output=True, timeout=60)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.decode("utf-8", "ignore")
    except Exception:
        pass
    # plano B: recupera trechos legíveis do binário (Word 97 guarda texto em UTF-16 ou cp1252)
    data = path.read_bytes()
    chunks = re.findall(rb"(?:[\x20-\x7e\xa0-\xff]\x00|\r\x00|\n\x00){20,}", data)
    text = "\n".join(c.decode("utf-16le", "ignore") for c in chunks)
    if len(text) < 200:
        chunks = re.findall(rb"[\x20-\x7e\xa0-\xff\r\n\t]{20,}", data)
        text = "\n".join(c.decode("cp1252", "ignore") for c in chunks)
    return text.replace("\r", "\n")


def _odt(path: Path) -> str:
    from bs4 import BeautifulSoup
    with zipfile.ZipFile(path) as z:
        xml = z.read("content.xml")
    soup = BeautifulSoup(xml, "xml")
    return "\n".join(el.get_text(" ", strip=True) for el in soup.find_all(["p", "h"]))


def _rtf(path: Path) -> str:
    from striprtf.striprtf import rtf_to_text
    return rtf_to_text(_read_text(path))


def _html(path: Path) -> str:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(_read_text(path), "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n")


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "ignore")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", "ignore")


def extract_text(path: Path, suffix: str, ocr: bool = True) -> str:
    """ocr=False pula o OCR de páginas escaneadas (útil quando a IA vai ler as imagens)."""
    suffix = suffix.lower()
    if suffix == ".pdf":
        return _pdf(path, ocr=ocr)
    if suffix == ".docx":
        return _docx(path)
    if suffix == ".doc":
        return _doc_legacy(path)
    if suffix == ".odt":
        return _odt(path)
    if suffix == ".rtf":
        return _rtf(path)
    if suffix in {".html", ".htm"}:
        return _html(path)
    if suffix in TEXT_SUFFIXES:
        return _read_text(path)
    if suffix in IMAGE_SUFFIXES:
        try:
            return ocr_image(Image.open(path))
        except Exception as exc:
            return f"[OCR indisponível: {exc}]"
    raise ValueError("Formato não suportado. Envie PDF, Word, ODT, RTF, TXT, HTML ou foto.")
