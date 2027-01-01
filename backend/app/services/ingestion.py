"""Extrai texto de qualquer arquivo de questões.

Formatos: PDF (com texto ou escaneado), DOCX, DOC antigo, ODT, RTF, TXT/MD/CSV,
HTML e imagens (JPG, PNG, WEBP, TIFF, BMP, GIF, HEIC de celular).
PDF escaneado: páginas sem texto passam por OCR automaticamente.
"""
from pathlib import Path
import csv as _csv
import io
import unicodedata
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



# ---------------------------------------------------------------- CSV/TSV
# S-352: .csv/.tsv era lido como texto cru e o parser nao reconhecia
# a linha delimitada (found=0). Com cabecalho conhecido
# (enunciado/alternativas/gabarito e variantes), cada linha vira o
# formato de texto que o parser ja le. Sem cabecalho conhecido, o
# texto volta cru (planilha qualquer nao vira questao forcada).
# Gabarito ausente/invalido fica ausente: Curadoria, nunca chute.
# S-803: "texto"/"comando" idem (cabecas fracas em
# _csv_colunas); sem elas a planilha inteira importava zero.
# S-814: "enunciado_da_questao"/"question_text" idem (cabecas
# fortes, como "texto_da_questao" ja era); importava zero e,
# ao lado de "texto", o texto-base roubava o enunciado.
_CSV_ENUNCIADO = {"enunciado", "pergunta", "questao", "statement",
                  "question", "stem", "texto_da_questao",
                  "enunciado_da_questao", "question_text",
                  "texto", "comando"}
# S-861: "alternatives" idem (ja vale na IA, S-851); sem ela
# a planilha inteira importava zero questoes.
_CSV_ALTERNATIVAS = {"alternativas", "opcoes", "options", "choices",
                     "alternatives"}
# S-519: coluna qualificada ("gabarito_oficial",
# "alternativa_correta", "letra_correta") idem; sem ela a
# questao importava sem o gabarito que estava na planilha.
# S-651: os demais qualificadores ja aceitos no texto/nome de
# arquivo ("gabarito_final"/"gabarito_preliminar"/
# "resposta_oficial"/"resposta_definitiva"/
# "gabarito_apos_recursos") idem; importava sem gabarito.
# S-663: "gabarito_apos_julgamento_dos_recursos"/
# "gabarito_apos_os_recursos" idem; importava sem gabarito.
# S-688: "gabarito_provisorio"/"resposta_provisoria" idem
# (sinonimo do preliminar ja aceito); importava sem gabarito.
# S-675: os demais qualificadores ja aceitos no texto/nome de
# arquivo ("gabarito_comentado"/"gabarito_revisado"/
# "resposta_final"/"gabarito_da_banca"...) idem.
# S-700: "gabarito_da_organizadora"/"resposta_da_organizadora"
# (idem banca/comissao organizadora) idem; importava sem
# gabarito.
# S-712: "gabarito_divulgado"/"resposta_divulgada" idem;
# importava sem gabarito.
# S-724: "gabarito_publicado"/"resposta_publicada" idem
# (sinonimo do divulgado); importava sem gabarito.
# S-738: "gabarito_homologado"/"resposta_homologada" idem;
# importava sem gabarito.
# S-739: "gabarito_nao_oficial"/"resposta_nao_oficial"
# idem (sinonimo do extraoficial); importava sem gabarito.
# S-740: "gabarito_divulgado_pela_organizadora"/"resposta_"
# "publicada_pela_comissao_examinadora" idem ao "pela banca";
# importava sem gabarito.
# S-752: "gabarito_apos_analise_dos_recursos" idem ao
# "gabarito_apos_julgamento_dos_recursos"; sem gabarito.
# S-753: "gabarito_republicado"/"resposta_republicada" idem
# ao retificado; importava sem gabarito.
# S-762: "gabarito_alterado"/"resposta_alterada" idem.
# S-764: "respostas_oficiais"/"gabaritos_oficiais" (plural)
# idem ao singular; importava sem gabarito.
# S-779: "opcao_correta"/"item_correto"/"resposta_certa"/
# "alternativa_certa"/"correct_option"/"correct_letter"/
# "correto" idem (ja valem como cabeca inline/campo da IA);
# importava sem gabarito.
_CSV_GABARITO = {"gabarito", "resposta", "resposta_correta", "correta",
                 "correct", "correct_answer", "answer", "gab",
                 "gabarito_oficial", "gabarito_definitivo",
                 "gabarito_final", "gabarito_preliminar",
                 "gabarito_provisorio",
                 "gabarito_oficial_provisorio",
                 "resposta_oficial", "resposta_definitiva",
                 "gabarito_apos_recursos", "gabarito_pos_recursos",
                 "gabarito_apos_julgamento_dos_recursos",
                 "gabarito_pos_julgamento_dos_recursos",
                 "gabarito_apos_os_recursos",
                 "resposta_apos_julgamento_dos_recursos",
                 "gabarito_comentado", "gabarito_atualizado",
                 "gabarito_divulgado", "gabarito_oficial_divulgado",
                 "resposta_divulgada",
                 "gabarito_publicado", "gabarito_oficial_publicado",
                 "resposta_publicada",
                 "gabarito_completo", "gabarito_revisado",
                 "gabarito_retificado", "gabarito_corrigido",
                 "gabarito_extraoficial", "gabarito_da_banca",
                 "gabarito_da_banca_examinadora",
                 "resposta_comentada", "resposta_atualizada",
                 "resposta_completa", "resposta_revisada",
                 "resposta_retificada", "resposta_corrigida",
                 "resposta_final", "resposta_preliminar",
                 "resposta_provisoria",
                 "resposta_extraoficial", "resposta_da_banca",
                 "gabarito_da_organizadora",
                 "gabarito_da_banca_organizadora",
                 "gabarito_da_comissao_organizadora",
                 "gabarito_da_comissao_examinadora",
                 "resposta_da_organizadora",
                 "resposta_da_banca_organizadora",
                 "resposta_da_comissao_organizadora",
                 "resposta_da_comissao_examinadora",
                 "gabarito_homologado", "resposta_homologada",
                 "gabarito_nao_oficial", "resposta_nao_oficial",
                 "gabarito_divulgado_pela_organizadora",
                 "gabarito_publicado_pela_comissao_examinadora",
                 "gabarito_divulgado_pela_banca",
                 "resposta_divulgada_pela_organizadora",
                 "resposta_publicada_pela_comissao_organizadora",
                 "resposta_publicada_pela_comissao_examinadora",
                 "gabarito_publicado_pela_comissao_organizadora",
                 "resposta_publicada_pela_banca",
                 "gabarito_apos_analise_dos_recursos",
                 "gabarito_apos_a_analise_dos_recursos",
                 "resposta_apos_analise_dos_recursos",
                 "gabarito_republicado", "resposta_republicada",
                 "gabarito_alterado", "resposta_alterada",
                 "respostas_oficiais", "gabaritos_oficiais",
                 "alternativa_correta", "letra_correta",
                 "opcao_correta", "item_correto",
                 "resposta_certa", "alternativa_certa",
                 "correct_option", "correct_letter", "correto",
                 # S-791: idem ao titulo/inline
                 "quadro_de_respostas", "chave_de_correcao",
                 # S-837: idem ao nome do arquivo (S-827)
                 "respostas_corretas", "gabaritos_corretos",
                 "gabarito_correto", "respostas_certas",
                 # S-849: "correct_choice"/"answer_key" (schema
                 # em ingles) e "opcao_certa" idem
                 "correct_choice", "answer_key", "opcao_certa",
                 # S-863: "letra_certa"/"item_certo" idem ao
                 # "certa/certo" ja aceito; sem gabarito.
                 "letra_certa", "item_certo"}
_CSV_COMENTARIO = {"comentario", "explicacao", "justificativa",
                   "explanation", "comentario_do_gabarito"}
_CSV_DISCIPLINA = {"disciplina", "materia", "subject"}
_CSV_ASSUNTO = {"assunto", "topico", "tema", "topic"}
_CSV_NUMERO = {"numero", "num", "n", "numero_da_questao", "id"}


def _csv_norm(cabecalho: str) -> str:
    h = unicodedata.normalize("NFKD", cabecalho or "")
    h = "".join(c for c in h if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "_", h).strip("_")


def _csv_colunas(cabecalhos: list[str]) -> dict | None:
    cols: dict = {"opcoes": {}}
    for i, bruto in enumerate(cabecalhos):
        h = _csv_norm(bruto)
        # S-531: alternativa numerada ("alternativa_1".."5",
        # "opcao1".."5") e a mesma sequencia A..E; sem ela a
        # planilha inteira importava zero questoes.
        # S-825: "choice_a".."choice_e"/"choice_1".."5" (schema
        # em ingles) idem; importava zero questoes.
        m = re.fullmatch(
            r"(?:alternativa|opcao|alt|option|choice)_?([a-e]|[1-5])", h)
        if m:
            bruto = m.group(1)
            letra = "ABCDE"[int(bruto) - 1] if bruto.isdigit() \
                else bruto.upper()
            cols["opcoes"][letra] = i
        elif h in "abcde" and len(h) == 1:
            cols["opcoes"][h.upper()] = i
        elif h in _CSV_ENUNCIADO:
            # "questao" ao lado de "enunciado" e o numero, nao o texto
            # S-803: "texto"/"comando" sao fracos como "questao"
            # (texto-base ao lado do enunciado nao o rouba, nem
            # vira numero); enunciado forte posterior manda.
            fraco = h in ("questao", "texto", "comando")
            if fraco and "enunciado" in cols:
                if h == "questao":
                    cols.setdefault("numero", i)
            elif not fraco and cols.get("_enunciado_fraco"):
                if cols["_enunciado_fraco"] == "questao":
                    cols.setdefault("numero", cols["enunciado"])
                cols["enunciado"] = i
                cols["_enunciado_fraco"] = False
            elif "enunciado" not in cols:
                cols["enunciado"] = i
                cols["_enunciado_fraco"] = h if fraco else False
        elif h in _CSV_ALTERNATIVAS:
            cols["alternativas"] = i
        elif h in _CSV_GABARITO:
            cols["gabarito"] = i
        elif h in _CSV_COMENTARIO:
            cols["comentario"] = i
        elif h in _CSV_DISCIPLINA:
            cols["disciplina"] = i
        elif h in _CSV_ASSUNTO:
            cols["assunto"] = i
        elif h in _CSV_NUMERO:
            cols["numero"] = i
    if "enunciado" not in cols:
        return None
    if len(cols["opcoes"]) < 2 and "alternativas" not in cols:
        # planilha so de gabarito (questao;gabarito): pares p/ o
        # extract_key ler, sem inventar questao
        if "gabarito" in cols and len(cabecalhos) <= 3:
            cols["so_gabarito"] = True
            return cols
        return None
    return cols


def _csv_opcoes_juntas(bruto: str) -> list[str]:
    texto = (bruto or "").strip()
    if not texto:
        return []
    # S-553: numeradas juntas ("1) x 2) y ...", "(1) x (2) y")
    # sao a mesma sequencia A..E das colunas numeradas (S-531);
    # sem isso a linha inteira era descartada (0 questoes). So
    # sequencia 1..n a partir do inicio da celula: numero solto
    # no meio do texto da alternativa nao corta.
    numerados = list(re.finditer(
        r"(?:^|[|\n;]|\s)\(?([1-5])\s*[\)\.\-–—:]\s*", texto))
    if numerados and numerados[0].start() == 0 and len(numerados) >= 2 \
            and [int(m.group(1)) for m in numerados] \
            == list(range(1, len(numerados) + 1)):
        partes = []
        for k, m in enumerate(numerados):
            fim = numerados[k + 1].start() \
                if k + 1 < len(numerados) else len(texto)
            partes.append(texto[m.end():fim].strip(" |\n;"))
        return partes
    # "A) x | B) y", "A) x; B) y" (S-363) ou "A) x B) y": corta nos
    # marcadores em ordem; ";" dentro do texto da alternativa
    # (sem marcador depois) nao corta
    # S-542: marcador "A - x"/"A: x"/"A] x"/"A} x" idem, como ja
    # valia no texto corrido; sem ele o marcador grudava no texto
    # da alternativa e o gabarito por texto exato nao casava.
    marcadores = list(re.finditer(
        r"(?:^|[|\n;])\s*[\(\[\{]?([A-Ea-e])\s*[\)\]\}\.\-–—:]\s*",
        texto))
    letras = [m.group(1).upper() for m in marcadores]
    if len(marcadores) >= 2 and letras == list("ABCDE"[:len(letras)]):
        partes = []
        for k, m in enumerate(marcadores):
            fim = marcadores[k + 1].start() if k + 1 < len(marcadores) else len(texto)
            partes.append(texto[m.end():fim].strip(" |\n;"))
        return partes
    # S-577: juntas separadas so por espaco ("A) x B) y C) z",
    # "(A) x (B) y") idem, como no texto corrido (S-256); sem
    # isso a linha inteira era descartada. So sequencia A..E em
    # ordem a partir do inicio da celula: marcador fora de ordem
    # ou no meio do texto nao corta.
    espacados = list(re.finditer(
        r"(?:^|\s)[\(\[\{]?([A-Ea-e])\s*[\)\]\}\.\-–—:]\s*", texto))
    letras_e = [m.group(1).upper() for m in espacados]
    if len(espacados) >= 2 and espacados[0].start() == 0 \
            and letras_e == list("ABCDE"[:len(letras_e)]):
        partes = []
        for k, m in enumerate(espacados):
            fim = espacados[k + 1].start() \
                if k + 1 < len(espacados) else len(texto)
            partes.append(texto[m.end():fim].strip(" |\n;"))
        return partes
    # sem marcadores: "x; y; z" tambem separa (S-363); com marcadores
    # fora de ordem, ";" pode ser da prosa e nao separa
    padrao = r"[|\n]" if marcadores else r"[|\n;]"
    partes = [p.strip() for p in re.split(padrao, texto) if p.strip()]
    return [re.sub(r"^[\(\[\{]?[A-Ea-e]\s*[\)\]\}\.\-–—:]\s*", "", p)
            for p in partes]


def _csv_gabarito(bruto: str, opcoes: dict[str, str]) -> str | None:
    g = (bruto or "").strip()
    # S-373: letra entre aspas na celula ("'b'") tambem e gabarito
    # S-442: colchete ("[B]", "letra [b]") e "opção b" idem, como
    # no texto (S-419/ANSWER_INLINE); Verdadeiro/Falso (S-371)
    # mapeiam p/ CERTO/ERRADO como certo/errado ja faziam.
    # S-579: separador entre a palavra e a letra ("Letra: B",
    # "alternativa: B", "letra - B") idem, como "Letra: B" no
    # texto corrido (S-492); sem ele a celula ficava sem gabarito
    m = re.fullmatch(
        r"(?:(?:letra|alternativa|op[cç][aã]o)\s*[:\-–—]?\s*)?"
        r"[\"'\(\[]?([A-Ea-e])[\"'\)\]]?[\.:]?",
        g, re.IGNORECASE)
    if m:
        letra = m.group(1).upper()
        return letra if opcoes.get(letra) else None
    if re.fullmatch(r"(?i)certo|certa|correto|verdadeiro", g):
        return "CERTO"
    if re.fullmatch(r"(?i)errado|errada|incorreto|falso", g):
        return "ERRADO"
    # S-801: posicao numerica ("2", "item 2", "opcao 2") idem a
    # letra, como alternativa_1..5 (S-531) e a IA (S-790); sem
    # ela a questao importava sem gabarito. Fora de 1..5 ou
    # posicao de alternativa vazia segue sem gabarito.
    m = re.fullmatch(
        r"(?:(?:letra|alternativa|op[cç][aã]o|item)\s*[:\-–—]?\s*)?"
        r"([1-5])[\.:]?", g, re.IGNORECASE)
    if m:
        letra = "ABCDE"[int(m.group(1)) - 1]
        return letra if opcoes.get(letra) else None
    # gabarito como texto exato da alternativa certa; S-363: texto
    # presente em duas alternativas e ambiguo — sem gabarito
    # (Curadoria), nunca a primeira letra em silencio
    alvo = _csv_norm(g)
    if alvo:
        casam = [letra for letra, texto in opcoes.items()
                 if _csv_norm(texto) == alvo]
        if len(casam) == 1:
            return casam[0]
    # S-567: letra + texto da alternativa ("B) dois", "B - dois",
    # "(B) dois") idem, como a letra sozinha e o texto sozinho ja
    # valiam. So quando o texto confere exatamente com a
    # alternativa da letra: texto de outra alternativa e conflito
    # e texto qualquer nao prova a letra — sem gabarito.
    m = re.fullmatch(
        r"\(?([A-Ea-e])\)\s*(.+)|([A-Ea-e])\s*[-–—:.]\s*(.+)", g)
    if m:
        letra = (m.group(1) or m.group(3)).upper()
        texto = m.group(2) or m.group(4)
        if opcoes.get(letra) and _csv_norm(texto) == _csv_norm(opcoes[letra]):
            return letra
    return None


def _csv_texto(texto: str, suffix: str) -> str:
    delimitadores = ["\t", ";", ",", "|"] if suffix == ".tsv" \
        else [";", ",", "\t", "|"]
    for delim in delimitadores:
        try:
            linhas = [l for l in _csv.reader(
                io.StringIO(texto), delimiter=delim)
                if any(c.strip() for c in l)]
        except _csv.Error:
            continue
        if len(linhas) < 2:
            continue
        cols = _csv_colunas(linhas[0])
        if not cols:
            continue

        def cel(linha, chave):
            i = cols.get(chave)
            if i is None or i >= len(linha):
                return ""
            # S-401: celula multilinha nao pode injetar linha no
            # texto gerado (enunciado com "\nGabarito: A" virava
            # gabarito antes das alternativas, ignorando a coluna).
            # Alternativas juntas mantem as quebras: sao o separador
            # entre A/B/C e cada parte ja e colapsada ao montar.
            if chave == "alternativas":
                return linha[i].strip()
            return " ".join(linha[i].split())

        if cols.get("so_gabarito"):
            pares = []
            for linha in linhas[1:]:
                numero = re.sub(r"\D", "", cel(linha, "enunciado"))
                letra = _csv_gabarito(cel(linha, "gabarito"),
                                      {l: l for l in "ABCDE"})
                # S-401: numero gigante derrubava o int() (>4300
                # digitos); fora da faixa de questao, pula o par.
                if numero and len(numero) <= 6 and int(numero) >= 1 and letra:
                    pares.append(f"{int(numero)}-{letra}")
            if pares:
                return "GABARITO\n" + " ".join(pares)
            continue
        blocos = []
        for ordem, linha in enumerate(linhas[1:], start=1):
            enunciado = cel(linha, "enunciado")
            opcoes = {letra: " ".join(linha[i].split())
                      for letra, i in cols["opcoes"].items()
                      if i < len(linha) and linha[i].strip()}
            if not opcoes and "alternativas" in cols:
                juntas = _csv_opcoes_juntas(cel(linha, "alternativas"))
                opcoes = {letra: " ".join(t.split())
                          for letra, t in zip("ABCDE", juntas) if t}
            if not enunciado or len(opcoes) < 2:
                continue
            numero_bruto = re.sub(r"\D", "", cel(linha, "numero"))
            # S-401: idem — gigante/zero vale a ordem da linha.
            numero = (int(numero_bruto)
                      if numero_bruto and len(numero_bruto) <= 6
                      and int(numero_bruto) >= 1 else ordem)
            disciplina, assunto = cel(linha, "disciplina"), cel(linha, "assunto")
            if disciplina:
                cabeca = f"QUESTAO {numero} | {disciplina}"
                if assunto:
                    cabeca += f" - {assunto}"
                bloco = [cabeca, enunciado]
            else:
                bloco = [f"QUESTAO {numero}. {enunciado}"]
            bloco += [f"{letra}) {opcoes[letra]}"
                      for letra in "ABCDE" if letra in opcoes]
            gabarito = _csv_gabarito(cel(linha, "gabarito"), opcoes)
            if gabarito:
                bloco.append(f"Gabarito: {gabarito}")
            comentario = cel(linha, "comentario")
            if comentario:
                bloco.append(f"Comentario: {comentario}")
            blocos.append("\n".join(bloco))
        if blocos:
            return "\n\n".join(blocos)
    return texto


def _html(path: Path) -> str:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(_read_text(path), "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    # S-396: alternativas em <ol type="a"><li> — a letra esta no
    # atributo, nao no texto; sem prefixar, os itens saiam sem
    # letra e a questao inteira sumia. So lista de 4-5 itens
    # (alternativas); lista numerada do enunciado nao mexe.
    for ol in soup.find_all("ol"):
        tipo = (ol.get("type") or "").strip()
        if tipo not in ("a", "A", "", "1"):
            continue
        itens = ol.find_all("li", recursive=False)
        if not 4 <= len(itens) <= 5:
            continue
        try:
            inicio = int(ol.get("start") or 1)
        except (TypeError, ValueError):
            inicio = 1
        if tipo not in ("a", "A") and inicio != 1:
            continue
        for k, li in enumerate(itens):
            if tipo in ("a", "A"):
                letra = chr(ord("A") + inicio - 1 + k)
                if letra > "E":
                    break
                marca = f"{letra}) "
            else:
                # S-418: <ol> numerico (padrao) tambem e alternativa
                # (S-382 em texto); o numero e do HTML, nao do texto.
                # Com A-E depois, os itens numerados ficam no
                # enunciado, como no original.
                marca = f"{k + 1}) "
            if not re.match(r"\s*(?:\(?[A-Ea-e]\s*[\)\.]|\d+\s*[\)\.])",
                            li.get_text(" ", strip=True)):
                # S-418: marca grudada no 1o texto do item; no
                # separado virava linha propria ("1)" sozinha) e
                # o fallback numerico nao reconhecia a sequencia
                primeiro = next(
                    (s for s in li.find_all(string=True)
                     if s.strip()), None)
                if primeiro is not None:
                    primeiro.replace_with(marca + str(primeiro).lstrip())
                else:
                    li.insert(0, marca)
    # S-353: get_text("\n") punha cada celula em linha propria e a
    # tabela vertical de gabarito (<td>1</td><td>B</td>) sumia.
    # Linha de tabela vira "celula | celula" (mesmo formato do DOCX);
    # tabela em contexto explicito de gabarito (titulo/legenda/
    # cabecalho) com linhas numero-letra vira pares "1-B 2-C" sob
    # titulo GABARITO. Tabela comum do enunciado, sem esse contexto,
    # nao vira gabarito (S-325).
    for tabela in soup.find_all("table"):
        if tabela.parent is None:
            continue  # ja substituida com a tabela externa
        linhas = []
        for tr in tabela.find_all("tr"):
            celulas = [c.get_text(" ", strip=True)
                       for c in tr.find_all(["td", "th"], recursive=False)]
            if any(celulas):
                linhas.append(celulas)
        contexto = ""
        legenda = tabela.find("caption")
        if legenda:
            contexto = legenda.get_text(" ", strip=True)
        if not re.search(r"gabarito|respostas", contexto, re.IGNORECASE):
            titulo = tabela.find_previous(
                ["h1", "h2", "h3", "h4", "h5", "h6"])
            contexto = titulo.get_text(" ", strip=True) if titulo else ""
        cabecalho = " ".join(linhas[0]) if linhas else ""
        eh_gabarito = bool(
            re.search(r"gabarito", contexto, re.IGNORECASE)
            or re.search(r"gabarito", cabecalho, re.IGNORECASE)
            or (re.search(r"quest", cabecalho, re.IGNORECASE)
                and re.search(r"resposta", cabecalho, re.IGNORECASE)))
        pares, extras = [], []
        if eh_gabarito:
            for celulas in linhas:
                if len(celulas) < 2:
                    continue
                m_num = re.fullmatch(
                    r"(?:quest\w*\s*)?(\d{1,4})\s*[\.\)]?",
                    celulas[0], re.IGNORECASE)
                m_letra = re.fullmatch(
                    r"\(?([A-Ea-eXx\*]|CERTO|ERRADO)\)?[\.:]?",
                    celulas[1], re.IGNORECASE)
                if m_num and m_letra:
                    pares.append(f"{int(m_num.group(1))}-"
                                 f"{m_letra.group(1).upper()}")
                    if len(celulas) > 2 and any(celulas[2:]):
                        extras.append(" | ".join(c for c in celulas[2:] if c))
        if len(pares) >= 2:
            m_tipo = re.search(r"tipo\s*(\d{1,3})", contexto,
                               re.IGNORECASE)
            titulo = (f"GABARITO - TIPO {m_tipo.group(1)}"
                      if m_tipo else "GABARITO")
            texto = "\n" + titulo + "\n" + " ".join(pares) + "\n"
            if extras:
                texto += "\n".join(extras) + "\n"
            tabela.replace_with(texto)
        else:
            tabela.replace_with(
                "\n" + "\n".join(
                    " | ".join(c for c in celulas if c)
                    for celulas in linhas) + "\n")
    return soup.get_text("\n")


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "ignore")
    # S-370b: UTF-16 SEM BOM (exportacao comum do Windows/Word):
    # utf-8-sig "decodifica" os bytes com NUL entre as letras e o
    # texto vira lixo (0 questoes). NUL sistematico num lado so
    # dos pares de bytes denuncia a codificacao.
    amostra = data[:8192]
    if len(amostra) >= 8 and b"\x00" in amostra:
        pares = len(amostra) // 2
        zeros_impar = amostra[1::2].count(0)  # utf-16le: ASCII + NUL
        zeros_par = amostra[0::2].count(0)    # utf-16be: NUL + ASCII
        if zeros_impar > pares * 0.3 and zeros_par < pares * 0.05:
            return data.decode("utf-16le", "ignore")
        if zeros_par > pares * 0.3 and zeros_impar < pares * 0.05:
            return data.decode("utf-16be", "ignore")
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
    if suffix in {".csv", ".tsv"}:
        return _csv_texto(_read_text(path), suffix)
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
