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
from PIL import Image, ImageOps, ImageSequence

try:  # fotos .heic/.heif do iPhone
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:  # pragma: no cover
    pass

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif", ".heic", ".heif"}
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".tsv", ".text"}
ALLOWED_SUFFIXES = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".html", ".htm"} | TEXT_SUFFIXES | IMAGE_SUFFIXES

# S-062: teto do que a importacao EXPANDE na RAM. O upload ja tinha
# teto comprimido (15/40 MB), mas DOCX/ODT sao ZIP: sem teto do
# descompactado, um zip bomb de poucos MB virava GB no parse
# (python-docx/lxml, z.read) e derrubava o processo (512 MB).
# Os tetos sao folgados p/ arquivo legitimo (XML de milhares de
# paginas cabe) e conferidos em fluxo, contando byte real — o
# tamanho declarado no cabecalho do ZIP pode mentir.
_MAX_ZIP_DESCOMPACTADO = 128 * 1024 * 1024
_MAX_ZIP_ENTRADA = 64 * 1024 * 1024
# Foto/pagina renderizada: teto de pixels antes de decodificar
# (PIL so barra acima de ~178 Mpx, ~700 MB em RGB). 60 Mpx cobre
# foto de celular atual com folga.
_MAX_PIXELS = 60_000_000
# S-321: teto de paginas/frames de TIFF/GIF no OCR (documento
# escaneado legitimo cabe; arquivo forjado com milhares de frames
# nao vira OCR sem fim).
_MAX_PAGINAS_IMAGEM = 100
# S-064: saida do antiword (.doc legado) lida em fluxo com teto.
# capture_output guardava a saida inteira na RAM: arquivo forjado
# fazia o subprocesso despejar GB e derrubar o processo. Acima do
# teto o processo morre e vale o plano B (trechos legiveis).
_MAX_ANTIWORD_SAIDA = 32 * 1024 * 1024


def _conferir_zip(path: Path) -> None:
    total = 0
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            lido = 0
            with z.open(info) as f:
                while True:
                    pedaco = f.read(1024 * 1024)
                    if not pedaco:
                        break
                    lido += len(pedaco)
                    total += len(pedaco)
                    if lido > _MAX_ZIP_ENTRADA or total > _MAX_ZIP_DESCOMPACTADO:
                        raise ValueError(
                            "Arquivo grande demais por dentro (conteudo expandido "
                            "acima do limite). Envie o documento em partes menores."
                        )


def _conferir_pixels(img: Image.Image) -> None:
    if img.size[0] * img.size[1] > _MAX_PIXELS:
        raise ValueError(
            "Imagem grande demais (dimensoes acima do limite). "
            "Reduza a foto e envie de novo."
        )


def _zoom_com_teto(page, zoom: float) -> float:
    """Zoom de renderizacao que nao passa do teto de pixels: pagina
    com mediabox gigante nao pode virar pixmap de GB na RAM."""
    w, h = page.rect.width, page.rect.height
    if w > 0 and h > 0 and (w * zoom) * (h * zoom) > _MAX_PIXELS:
        return zoom * (_MAX_PIXELS / ((w * zoom) * (h * zoom))) ** 0.5
    return zoom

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


def _achatar_alpha(img: Image.Image) -> Image.Image:
    """S-301: compoe transparencia sobre branco. convert("RGB") puro
    descarta o alpha e o RGB do pixel transparente (0,0,0) vira preto:
    print com fundo transparente perdia o texto no OCR e na IA."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        fundo = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(fundo, rgba).convert("RGB")
    return img


def prepare_image(img: Image.Image) -> Image.Image:
    """Endireita foto de celular (EXIF), passa para tons de cinza e amplia se for pequena."""
    _conferir_pixels(img)  # S-062: antes de decodificar de verdade
    img = _achatar_alpha(ImageOps.exif_transpose(img))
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
    aberta = Image.open(path)
    _conferir_pixels(aberta)  # S-062
    img = _achatar_alpha(ImageOps.exif_transpose(aberta)).convert("RGB")
    img.thumbnail((2000, 2000))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue(), "image/jpeg"


def pdf_page_images(path: Path, pages: list[int], zoom: float = 1.6) -> list[tuple[bytes, str]]:
    out = []
    with fitz.open(path) as doc:  # S-121: fecha o PDF
        for i in pages:
            z = _zoom_com_teto(doc[i], zoom)  # S-062
            pix = doc[i].get_pixmap(matrix=fitz.Matrix(z, z))
            out.append((pix.tobytes("png"), "image/png"))
    return out


def scanned_pdf_pages(path: Path) -> list[int]:
    with fitz.open(path) as doc:  # S-121: fecha o PDF
        return [i for i, p in enumerate(doc) if len(p.get_text("text").strip()) < 40]


def _pdf_pagina_texto(page) -> str:
    """S-340: pagina em 2 colunas lida coluna a coluna. O
    get_text(sort=True) ordena por y e intercala as colunas linha
    a linha ("A) ... A) ..." na mesma linha), fundindo questoes e
    perdendo metade; os blocos do PyMuPDF tambem fundem as duas
    colunas, por isso a unidade aqui e a LINHA (dict). So desvia
    do sort=True com duas colunas claras: linhas dos dois lados
    do meio, sobreposicao vertical e pouco texto atravessando o
    meio (titulo/rodape que atravessa vai antes/depois)."""
    linhas = []
    for bloco in page.get_text("dict")["blocks"]:
        if bloco.get("type") != 0:
            continue
        for linha in bloco["lines"]:
            texto = "".join(s["text"] for s in linha["spans"]).strip()
            if texto:
                x0, y0, x1, y1 = linha["bbox"]
                linhas.append((x0, y0, x1, y1, texto))
    meio = page.rect.width / 2
    esquerda = [l for l in linhas if l[2] <= meio + 10]
    direita = [l for l in linhas if l[0] >= meio - 10]
    _ids = {id(l) for l in esquerda + direita}
    atravessa = [l for l in linhas if id(l) not in _ids]
    def _chars(ls):
        return sum(len(l[4]) for l in ls)
    total = _chars(linhas)
    if (len(esquerda) < 3 or len(direita) < 3 or not total
            or _chars(esquerda) < 0.2 * total
            or _chars(direita) < 0.2 * total
            or _chars(atravessa) > 0.25 * total):
        return page.get_text("text", sort=True)
    # colunas de verdade se sobrepoem na vertical; texto recuado
    # embaixo do enunciado nao e segunda coluna
    topo = max(min(l[1] for l in esquerda), min(l[1] for l in direita))
    base = min(max(l[3] for l in esquerda), max(l[3] for l in direita))
    if base - topo < 50:
        return page.get_text("text", sort=True)
    ordem = lambda ls: sorted(ls, key=lambda l: (l[1], l[0]))
    antes = [l for l in atravessa if l[3] <= topo]
    _antes = {id(l) for l in antes}
    depois = [l for l in atravessa if id(l) not in _antes]
    return "\n".join(l[4] for l in
                      ordem(antes) + ordem(esquerda) + ordem(direita) + ordem(depois))


def _pdf(path: Path, ocr: bool = True) -> str:
    parts = []
    with fitz.open(path) as doc:  # S-121: fecha o PDF
        for page in doc:
            text = _pdf_pagina_texto(page)
            if ocr and len(text.strip()) < 40:  # página escaneada (só imagem) -> OCR
                try:
                    z = _zoom_com_teto(page, 2.0)  # S-062
                    pix = page.get_pixmap(matrix=fitz.Matrix(z, z))  # ~144 dpi: bem mais rápido, mesma leitura
                    text = ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))))
                except Exception:
                    pass
            parts.append(text)
    return "\n\n".join(parts)


def _docx_texto(elemento, W: str) -> str:
    """S-311: texto de paragrafo/celula percorrendo os descendentes
    em ordem: w:t entra, w:br/w:cr viram quebra de linha e w:tab
    vira tab. Antes "".join so de w:t descartava as quebras
    internas e as alternativas colavam ("A) xB) y"), zerando o
    parse. Paragrafo novo dentro da celula tambem quebra linha."""
    partes: list[str] = []
    primeiro_paragrafo = True
    for el in elemento.iter():
        if el.tag == W + "t":
            partes.append(el.text or "")
        elif el.tag in (W + "br", W + "cr"):
            partes.append("\n")
        elif el.tag == W + "tab":
            partes.append("\t")
        elif el.tag == W + "p":
            if primeiro_paragrafo:
                primeiro_paragrafo = False
            else:
                partes.append("\n")
    return "".join(partes)


def _docx(path: Path) -> str:
    """Parágrafos e tabelas na ordem do documento. Se o Word numerou sozinho
    (lista automática 1., 2. / a), b)), recoloca os números/letras no texto."""
    from docx import Document
    _conferir_zip(path)  # S-062: teto descompactado antes do parse
    doc = Document(path)
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    fmt = _docx_num_formats(doc, W)
    style_num = _docx_style_numbering(doc, W)
    lines: list[str] = []
    q_count: dict[str, int] = {}
    q_list = None  # a primeira lista decimal do documento é a das questões
    opt_count = 0
    opt_list = None  # numId da lista de alternativas em andamento
    for child in doc.element.body.iterchildren():
        if child.tag == W + "p":
            text = _docx_texto(child, W).strip()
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
                    # S-342: lista nova (numId trocou = Word reiniciou)
                    # recomeca em A; antes so a 1a questao ganhava letras
                    if opt_list is not None and num_id != opt_list:
                        opt_count = 0
                    opt_list = num_id
                    opt_count += 1
                    if opt_count <= 5:
                        text = f"{'ABCDE'[opt_count - 1]}) {text}"
                elif kind == "decimal":
                    q_list = q_list or num_id
                    q_count[num_id] = q_count.get(num_id, 0) + 1
                    opt_count = 0
                    opt_list = None
                    text = f"QUESTÃO {q_count[num_id]}. {text}"
            elif text and opt_count and (
                    opt_count >= 4
                    or re.match(r"(?i)^(\d+\s*[\.\)]|quest[ãa]o\b|"
                                r"gabarito\b|resposta\b)", text)):
                # S-342: enunciado digitado/"Gabarito: X" entre as
                # alternativas = proxima questao recomeca em A.
                # Antes opt_count so zerava em lista decimal de
                # questoes e passava de 5 para sempre (so a 1a
                # questao ganhava letras). Continuacao de
                # alternativa (sem marcador, antes da D) nao zera.
                opt_count = 0
                opt_list = None
            lines.append(text)
        elif child.tag == W + "tbl":
            for row in child.iter(W + "tr"):
                cells = [_docx_texto(c, W).strip() for c in row.iter(W + "tc")]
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


def _antiword_texto(path: Path) -> str | None:
    """Roda o antiword com teto de saida e de tempo; None = plano B."""
    import threading

    proc = subprocess.Popen(
        ["antiword", "-w", "0", str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    # read() bloqueia se o processo travar sem escrever: o timer
    # mata aos 60s (mesmo teto do subprocess.run anterior).
    timer = threading.Timer(60, proc.kill)
    timer.start()
    try:
        pedacos, total = [], 0
        while True:
            pedaco = proc.stdout.read(64 * 1024)
            if not pedaco:
                break
            total += len(pedaco)
            if total > _MAX_ANTIWORD_SAIDA:
                proc.kill()
                proc.wait()
                return None
            pedacos.append(pedaco)
        proc.wait()
    finally:
        timer.cancel()
    saida = b"".join(pedacos)
    if proc.returncode == 0 and saida.strip():
        return saida.decode("utf-8", "ignore")
    return None


def _doc_legacy(path: Path) -> str:
    try:
        texto = _antiword_texto(path)
        if texto:
            return texto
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
    _conferir_zip(path)  # S-062: teto descompactado antes de ler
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
        aberta = Image.open(path)
        _conferir_pixels(aberta)  # S-062: recusa nao vira "OCR indisponivel"
        try:
            # S-321: TIFF/GIF multipagina so OCR da 1a pagina/frame;
            # o resto do documento sumia em silencio. Todas as
            # paginas/frames com teto, texto juntado na ordem.
            textos = []
            for frame in ImageSequence.Iterator(aberta):
                if len(textos) >= _MAX_PAGINAS_IMAGEM:
                    break
                _conferir_pixels(frame)
                textos.append(ocr_image(frame.copy()))
            return "\n\n".join(textos)
        except Exception as exc:
            return f"[OCR indisponível: {exc}]"
    raise ValueError("Formato não suportado. Envie PDF, Word, ODT, RTF, TXT, HTML ou foto.")
