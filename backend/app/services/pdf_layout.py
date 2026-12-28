"""Leitor de PDFs "impressos" de sites/apps de questões (ex.: Microsoft Print to PDF).

Nesses PDFs as letras A–E, o "Questão 935" e o círculo "A alternativa correta é a C"
viram desenho, não texto. Sobra só o texto do enunciado e das alternativas, mas a
POSIÇÃO de cada bloco entrega a estrutura:

  enunciado ............ bloco na margem esquerda
      alternativa ...... blocos recuados (um por alternativa, em ordem A, B, C…)
  resolução ............ bloco na margem esquerda seguido de "(A) Incorreta. …"
      "(C) Correta." ... diz o gabarito da questão

As resoluções vêm na mesma ordem das questões, então cada resolução é ligada à
questão mais antiga que ainda não tem gabarito.
"""
from __future__ import annotations

import re
from pathlib import Path

LETTERS = "ABCDE"
# S-120: mesmo teto de pixels do S-062 (ingestion). O OCR do layout
# renderizava a pagina inteira em zoom 2.0 (e o circulo do gabarito
# em z=8) sem teto: mediabox gigante virava pixmap de GB na RAM.
_MAX_PIXELS = 60_000_000


def _zoom_com_teto(largura: float, altura: float, zoom: float) -> float:
    if largura > 0 and altura > 0 and (largura * zoom) * (altura * zoom) > _MAX_PIXELS:
        return zoom * (_MAX_PIXELS / ((largura * zoom) * (altura * zoom))) ** 0.5
    return zoom
# S-307: marcador minusculo explicito no inicio do bloco.
_OPT_MINUSCULA = re.compile(r"^[\(\[]?\s*([a-e])\s*[\)\].]\s*(?=\S)")
_PROSA_ANTES = re.compile(
    r"(al[ií]nea|inciso|artigo|par[áa]grafo|item|letra)\s*$", re.IGNORECASE)
ANALYSIS = re.compile(r"^\(([A-E])\)\s*(Correta|Incorreta|Certa|Errada)?", re.IGNORECASE)
# S-296: so forma explicita. O padrao antigo (IGNORECASE, "correta e a"
# opcional) transformava o artigo "a" e a conjuncao "e" em gabarito
# ("gabarito a seguir" -> A, "alternativa e a justificativa" -> E) e
# perdia "Gabarito: C". Letra solta tem que ser maiuscula; minuscula
# so apos dois-pontos/traco explicito.
SAYS_ANSWER = re.compile(
    r"\b(?i:alternativa)\s+(?i:correta)\s+(?:é|e)\s+(?:a\s+)?\(?([A-E])\)?\b"
    # S-362: "Resposta correta: C" / "resposta: C" tambem declara
    r"|\b(?i:gabarito|resposta|alternativa|letra)(?:\s+(?i:correta|certa))?\s*(?:[:\-–]\s*\(?([A-Ea-e])\)?\b|\(?([A-E])\)?\b)")


def fix_ligatures(text: str) -> str:
    """Esses PDFs trocam "fi"/"fl" por um acento solto + espaço ("å rmativa" = afirmativa)."""
    text = re.sub("\u030a ?", "fi", text)
    return re.sub("\u030c ?", "fl", text)


def _blocks(path: Path) -> list[tuple[float, str]]:
    import fitz
    out = []
    with fitz.open(path) as doc:  # S-121: fecha o PDF
        for page in doc:
            for b in page.get_text("blocks", sort=True):
                if b[6] != 0:  # só blocos de texto
                    continue
                txt = re.sub(r"\s+", " ", fix_ligatures(b[4])).strip()
                if txt:
                    out.append((round(b[0]), txt))
    return out


def looks_like_layout_pdf(path: Path) -> bool:
    """Texto sem marcadores de alternativa, mas com blocos recuados em série."""
    try:
        blocks = _blocks(path)
    except Exception:
        return False
    if len(blocks) < 10:
        return False
    text = "\n".join(t for _, t in blocks)
    has_markers = len(re.findall(r"(?m)^\s*[\(\[]?[A-Ea-e]\s*[\)\.\-]\s+(?!Incorreta|Correta|Certa|Errada)\w", text)) >= 5
    left = min(x for x, _ in blocks)
    indented = sum(1 for x, t in blocks if x > left + 15 and not ANALYSIS.match(t))
    return not has_markers and indented >= 8


Q_MARK = re.compile(r"^(?:.{0,6}\s)?Q\w{2,5}o\s+(\d{1,5})\b", re.IGNORECASE)          # "Questão 967" (OCR)
R_MARK = re.compile(r"Resolu\w{2,5}\s+d\w\s+Q\w{2,5}o\s+(\d{1,5})\b", re.IGNORECASE)  # "Resolução da Questão 935"
PAGE_NO = re.compile(r"(\d{1,5})\s*/\s*(\d{2,5})\s*$")                                     # rodapé "1451 / 5738"


def _ocr_marks(page, lang: str) -> tuple[list[tuple[float, str, int]], int | None]:
    """OCR só para achar os títulos desenhados (Questão N / Resolução da Questão N) e o nº da página."""
    import io
    import fitz
    import pytesseract
    from PIL import Image
    zoom = _zoom_com_teto(page.rect.width, page.rect.height, 2.0)  # S-120
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    for b in page.get_text("blocks"):
        if b[6] == 0:  # texto que já sai do PDF: pinta de branco, o OCR não precisa ler de novo
            draw.rectangle([b[0] * zoom - 2, b[1] * zoom - 2, b[2] * zoom + 2, b[3] * zoom + 2], fill=255)
    data = pytesseract.image_to_data(img, lang=lang, config="--psm 3", output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list] = {}
    for k, w in enumerate(data["text"]):
        if w.strip():
            lines.setdefault((data["block_num"][k], data["par_num"][k], data["line_num"][k]), []).append((data["top"][k], w))
    marks, book_page = [], None
    for key, words in lines.items():
        text = " ".join(w for _, w in words).strip()
        y = min(t for t, _ in words) / zoom
        if re.search(r"alternativa\s+correta", text, re.IGNORECASE):
            letter = _badge_letter(page, data, key, zoom)
            if letter:
                marks.append((y, "A", letter))
            continue
        if m := R_MARK.search(text):
            marks.append((y, "R", int(m.group(1))))
        elif m := Q_MARK.search(text):
            marks.append((y, "Q", int(m.group(1))))
        elif (m := PAGE_NO.search(text)) and y > page.rect.height * 0.85:
            book_page = int(m.group(1))
    return marks, book_page


def _badge_letter(page, data, key, zoom: float) -> str | None:
    """Lê a letra dentro do círculo colorido de "A alternativa correta é a (C)".
    Renderiza só esse pedacinho da página em alta resolução para não confundir C com E."""
    import io
    from collections import Counter
    import fitz
    import pytesseract
    from PIL import Image, ImageOps
    idx = [k for k in range(len(data["text"])) if (data["block_num"][k], data["par_num"][k], data["line_num"][k]) == key]
    word = [k for k in idx if re.search(r"corret", data["text"][k], re.I)]
    if not word:
        return None
    k = word[-1]  # mede pela palavra "correta" (o círculo é mais alto que o texto)
    top, h = data["top"][k] / zoom, data["height"][k] / zoom
    x0 = (data["left"][k] + data["width"][k]) / zoom
    clip = fitz.Rect(x0, top - h * 1.5, x0 + h * 9, top + h * 2.5)
    z = _zoom_com_teto(clip.width, clip.height, 8.0)  # S-120
    crop = Image.open(io.BytesIO(page.get_pixmap(matrix=fitz.Matrix(z, z), clip=clip, colorspace=fitz.csGRAY).tobytes("png")))
    tones = Counter(v for v in crop.getdata() if 60 < v < 215)
    if not tones:
        return None
    tone = tones.most_common(1)[0][0]  # cor do círculo
    w, hh = crop.size
    px = crop.load()
    need = h * z * 0.3
    cols = [x for x in range(w) if sum(1 for y in range(0, hh, 2) if abs(px[x, y] - tone) <= 12) * 2 >= need]
    rows = [y for y in range(hh) if sum(1 for x in range(0, w, 2) if abs(px[x, y] - tone) <= 12) * 2 >= need]
    if not cols or not rows:
        return None
    circle = crop.crop((min(cols), min(rows), max(cols) + 1, max(rows) + 1))
    letter = circle.point(lambda v: 0 if v > tone + (255 - tone) * 0.6 else 255)  # letra branca -> preta
    from PIL import ImageDraw
    cw, ch = letter.size
    for corner in ((0, 0), (cw - 1, 0), (0, ch - 1), (cw - 1, ch - 1)):
        if letter.getpixel(corner) == 0:
            ImageDraw.floodfill(letter, corner, 255)  # fundo branco fora do círculo não é letra
    box = ImageOps.invert(letter).getbbox()
    if not box:
        return None
    letter = ImageOps.expand(letter.crop(box), border=20, fill=255)
    for psm in (10, 8, 13):
        t = pytesseract.image_to_string(letter, config=f"--psm {psm} -c tessedit_char_whitelist=ABCDE").strip()
        if len(t) == 1 and t in "ABCDE":
            return t
    return None


def _answer_of(analysis: list, head: str, n_opts: int = 0) -> str | None:
    """Gabarito da resolução: dedução só com verdict de TODAS as
    alternativas da questão (S-176 L19). Com análise parcial, a "única
    incorreta/correta" pode ser artefato do corte de página — deduzir
    inventava gabarito; sem dedução, a questão aguarda na Curadoria.
    Declaração explícita no texto ("a alternativa correta é a X")
    continua valendo."""
    verdicts = {}
    for a in analysis:
        m = ANALYSIS.match(a)
        if m and m.group(2):
            verdicts[m.group(1).upper()] = m.group(2).lower() in ("correta", "certa")
    if n_opts and set(LETTERS[:n_opts]) <= set(verdicts):
        right = [L for L in LETTERS[:n_opts] if verdicts[L]]
        wrong = [L for L in LETTERS[:n_opts] if not verdicts[L]]
        if len(right) == 1:
            return right[0]
        if len(wrong) == 1 and len(right) == n_opts - 1:
            return wrong[0]  # "assinale a INCORRETA": as outras são corretas
    # S-328: mencao a alternativa ERRADA no cabecalho da resolucao
    # ("alternativa B esta incorreta", "quem marcou a letra B
    # errou") nao e declaracao de gabarito. Pula o match quando o
    # veredito negativo vem colado nele e procura o proximo.
    for m in SAYS_ANSWER.finditer(head or ""):
        depois = (head or "")[m.end():m.end() + 30]
        # S-362: negacao tambem e veredito negativo ("nao esta
        # correta", "e falsa", "nao acertou"), nao so incorreta/errada
        if re.match(r"\s*,?\s*(?:(?:não|nao)\s+"
                    r"(?:está\s+|esta\s+|é\s+|e\s+|foi\s+)?(?:a\s+)?"
                    r"(?:correta|correto|certa|certo|acertou)\b"
                    r"|(?:está\s+|esta\s+|é\s+|e\s+)?"
                    r"(?:incorreta|incorreto|errada|errado|errou|"
                    r"falsa|falso)\b)",
                    depois, re.IGNORECASE):
            continue
        return next(g for g in m.groups() if g).upper()
    return None


def parse_layout_pdf(path: Path, ocr_lang: str = "", subject: str = "Não classificada") -> dict:
    """Monta as questões pela posição dos blocos. Com OCR disponível, lê também os
    números ("Questão 935") e liga cada resolução à questão certa, mesmo que o PDF
    tenha páginas puladas."""
    import fitz
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    events: list[tuple] = []  # ("gap",) | ("mark", tipo, n) | ("block", x, texto)
    last_book = None
    with fitz.open(path) as doc:  # S-121: fecha o PDF
        for page in doc:
            items = []
            for b in page.get_text("blocks", sort=True):
                if b[6] == 0:
                    t = re.sub(r"\s+", " ", fix_ligatures(b[4])).strip()
                    if t:
                        items.append((b[1], 1, ("block", round(b[0]), t)))
            if ocr_lang:
                try:
                    marks, book = _ocr_marks(page, ocr_lang)
                except Exception:
                    marks, book = [], None
                if book is not None and last_book is not None and book != last_book + 1:
                    events.append(("gap",))  # o PDF pulou páginas do material original
                last_book = book if book is not None else (last_book + 1 if last_book is not None else None)
                items += [(y, 0, ("mark", kind, n)) for y, kind, n in marks]
            events += [it[2] for it in sorted(items, key=lambda i: (i[0], i[1]))]
    blocks = [e for e in events if e[0] == "block"]
    if not blocks:
        return empty
    left = min(e[1] for e in blocks)
    use_marks = any(e[0] == "mark" for e in events)

    groups: list[dict] = []
    cur = None

    def new(kind, n=None):
        nonlocal cur
        cur = {"kind": kind, "n": n, "head": [], "opts": [], "analysis": [], "cut": False}
        groups.append(cur)

    for e in events:
        if e[0] == "gap":
            if cur:
                cur["cut"] = True  # pode ter perdido alternativas na página que falta
            cur = None  # o que vier antes do próximo título é resto de questão que não está no arquivo
            continue
        if e[0] == "mark":
            if e[1] == "A":
                if cur is not None:
                    cur["badge"] = e[2]
            else:
                new("Q" if e[1] == "Q" else "R", e[2])
            continue
        _, x, t = e
        if ANALYSIS.match(t):
            k = "analysis"
        else:
            k = "indent" if x > left + 15 else "left"
        if cur is None:
            if use_marks:
                continue
            new("?")
        if not use_marks and k == "left" and (cur["opts"] or cur["analysis"]):
            new("?")  # sem OCR: cada bloco na margem abre uma questão/resolução nova
        if k == "analysis":
            cur["analysis"].append(t)
        elif cur["analysis"]:
            cur["analysis"][-1] += " " + t
        elif k == "left" and not cur["opts"]:
            cur["head"].append(t)
        elif k == "left":
            cur["analysis"].append(t)  # texto da resolução depois das alternativas
        elif (_om := _OPT_MINUSCULA.match(t)) and not cur["analysis"] and (
                # S-307: marcador minusculo da letra esperada abre
                # alternativa (antes fundia na anterior e deslocava
                # as letras); prosa "alinea b)..." segue fundindo.
                (_om.group(1).upper() == LETTERS[len(cur["opts"])]
                 if len(cur["opts"]) < 5 else _om.group(1) == "a")
                and not (cur["opts"] and _PROSA_ANTES.search(cur["opts"][-1]))):
            if len(cur["opts"]) >= 5:
                new("?")  # a) da proxima questao nao funde na E
            cur["opts"].append(t[_om.end():].strip())
        elif cur["opts"] and t[:1].islower():
            cur["opts"][-1] += " " + t  # alternativa que continua na página seguinte
        elif len(cur["opts"]) >= 5:
            # 6º bloco indentado sem enunciado novo: alternativas órfãs (página pulada).
            # Não funde na questão anterior; vira grupo sem enunciado e é descartado depois.
            new("?")
            cur["opts"].append(t)
        else:
            cur["opts"].append(t)

    def answer_of(g, n_opts=0):
        if g.get("badge"):
            return g["badge"]  # o próprio material diz "A alternativa correta é a X"
        return _answer_of(g["analysis"], " ".join(g["head"]), n_opts)

    # Trava de segurança do vínculo resolução->questão: em PDF com páginas puladas,
    # a resolução seguinte nem sempre é da questão mais antiga sem gabarito (no arquivo
    # de teste, só 1 de 17 vínculos por ordem estava certo). Gabarito só entra se o
    # texto da resolução realmente falar daquela questão (palavras significativas em
    # comum com enunciado+alternativas); senão a questão aguarda na Curadoria.
    import unicodedata
    _STOP = set("a o e de da do das dos em no na nos nas um uma que se por pelo pela para com sem ao aos "
                "é são foi ser como mais mas ou quando muito já também sua seu esta este isso esse essa "
                "entre sobre após antes durante conforme segundo termos artigo alternativa correta "
                "incorreta questão assinale afirmativa deve pode pois apenas".split())

    def _words(t):
        t = unicodedata.normalize("NFKD", (t or "").lower())
        t = "".join(c for c in t if not unicodedata.combining(c))
        return {w for w in re.findall(r"[a-z]{4,}", t) if w not in _STOP}

    def link_ok(q, expl):
        qw = _words(q["statement"] + " " + " ".join(q["options"].values()))
        return len(qw & _words(expl)) >= 5

    from collections import Counter
    sizes = Counter(len(g["opts"]) for g in groups if g["kind"] != "R" and not g["cut"] and 2 <= len(g["opts"]) <= 5)
    usual = sizes.most_common(1)[0][0] if sizes else 2
    questions, by_number, pending = [], {}, []
    # S-176 (L19): número duplicado (OCR/seções) é ambíguo — a
    # resolução não cola em nenhuma das questões com aquele número,
    # em vez de sobrescrever by_number e colar na última.
    ambiguous: set[int] = set()
    answers: dict[int, tuple[dict, str]] = {}
    for g in groups:
        is_res = g["kind"] == "R" or (g["kind"] == "?" and g["analysis"] and not g["opts"])
        if is_res:
            expl = (" ".join(g["head"]) + "\n" + "\n".join(g["analysis"])).strip()
            if g["n"] is not None:
                if g["n"] in answers:
                    ambiguous.add(g["n"])  # duas resoluções, mesmo número
                else:
                    answers[g["n"]] = (g, expl)
            elif pending:
                q = pending.pop(0)
                a = answer_of(g, sum(1 for v in q["options"].values() if v))
                if a and q["options"].get(a) and link_ok(q, expl):
                    q["correct"] = a
                    q["explanation"] = expl
                # sem vínculo confiável: não inventa gabarito; fica aguardando na Curadoria
            continue
        if not (2 <= len(g["opts"]) <= 5) or (g["cut"] and len(g["opts"]) < usual):
            continue  # questão cortada (página faltando) ou sem alternativas
        stmt = " ".join(g["head"]).strip()
        if len(stmt) < 15:
            continue
        number = g["n"] or len(questions) + 1
        opts = {L: (g["opts"][i] if i < len(g["opts"]) else "") for i, L in enumerate(LETTERS)}
        badge = g.get("badge")  # selo "A alternativa correta é a X" na própria questão (OCR)
        q = {"number": number, "subject": subject,
             "topic": subject if subject != "Não classificada" else "Não classificado",
             "statement": stmt, "options": opts,
             "correct": badge if badge and opts.get(badge) else None,
             "explanation": "", "legal_basis": ""}
        questions.append(q)
        if number in by_number:
            ambiguous.add(number)
        else:
            by_number[number] = q
        if g["n"] is None:
            pending.append(q)
    for n, (g, expl) in answers.items():
        q = by_number.get(n) if n not in ambiguous else None
        a = answer_of(g, sum(1 for v in q["options"].values() if v)) if q else None
        if q and a and q["options"].get(a) and link_ok(q, expl):
            q["correct"] = a
            q["explanation"] = expl
    return {
        "questions": questions,
        "found": len(questions),
        "with_answer": sum(1 for q in questions if q["correct"]),
        "with_explanation": sum(1 for q in questions if q["explanation"]),
        "answers_in_file": len(answers),
    }
