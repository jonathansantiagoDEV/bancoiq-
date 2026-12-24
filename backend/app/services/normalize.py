"""Padroniza o texto vindo de qualquer fonte (PDF, Word, foto/OCR, TXT…)
antes de procurar questões. Não muda o conteúdo, só a forma:
  * caracteres "estranhos" (ligaduras, aspas, travessões, espaços especiais);
  * palavras quebradas com hífen no fim da linha;
  * marcadores de alternativa em formatos diferentes -> "A) texto";
  * alternativas na mesma linha ("a) x b) y c) z") -> uma por linha;
  * "Questão nº 5", "Q.5", "QUESTÃO-05" -> "QUESTÃO 5".
"""
import re
import unicodedata

_CHAR_MAP = {
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u00a0": " ", "\u2002": " ", "\u2003": " ", "\u2009": " ", "\u202f": " ",
    "\u200b": "", "\u00ad": "", "\ufeff": "",
    "\uf0b7": "•", "\u25cf": "•", "\u25aa": "•",
}

# alternativa no início da linha: "A)", "(A)", "a)", "A.", "A -", "A –", "[A]", "A:"
_OPT_FORMS = re.compile(r"^\s*(?:[\(\[]\s*([A-Ea-e])\s*[\)\]]\s*|([A-Ea-e])\s*\)\s*|([A-Ea-e])\s*[\.\-–—:]\s+)(?=\S)")
# várias alternativas na mesma linha: "... b) texto c) texto"
_INLINE_OPT = re.compile(r"\s+[\(\[]?([B-Eb-e])\s*[\)\]]\s+(?=\S)")
_Q_FORMS = re.compile(
    r"^\s*(?:(?:QUEST[ÃA]O|Quest[ãa]o)\s*(?:n\.?\s*[ºo°]|n[ºo°]|N[ºo°])?\s*[\.\-–—]?\s*|Q[\.\s]?)(\d{1,4})\b"
)
_MATRIX_LINE = re.compile(r"^\s*Q[\.\s]?\d{1,4}\s*[:\-–—]\s*[A-E]\b")


def _fix_options(line: str) -> list[str]:
    m = _OPT_FORMS.match(line)
    if not m:
        return [line]
    # Evita tratar como alternativa frases comuns ("A. Lei...") só quando a letra
    # é maiúscula + ponto e a linha é longa demais; deixamos o parser decidir pela ordem A,B,C…
    first = (m.group(1) or m.group(2) or m.group(3)).upper()
    rest = line[m.end():]
    out = [f"{first}) "]
    # divide alternativas grudadas na mesma linha, em ordem (B depois de A, C depois de B…)
    expected = chr(ord(first) + 1)
    pos = 0
    for im in _INLINE_OPT.finditer(rest):
        letter = im.group(1).upper()
        if letter != expected:
            continue
        out[-1] += rest[pos:im.start()]
        out.append(f"{letter}) ")
        pos = im.end()
        expected = chr(ord(letter) + 1)
    out[-1] += rest[pos:]
    # só aceita a divisão se encontrou ao menos B e C (evita falsos positivos tipo "a) art. 5 b) ...")
    if len(out) == 2:
        return [f"{first}) {rest}"]
    return out


def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    for k, v in _CHAR_MAP.items():
        text = text.replace(k, v)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n")
    # palavra quebrada: "consti-\ntucional" -> "constitucional"
    text = re.sub(r"([a-záéíóúâêôãõç])-\n([a-záéíóúâêôãõç])", r"\1\2", text)
    out: list[str] = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        # negrito de Markdown em volta da alternativa: "**C) texto**" = gabarito destacado -> vira "C) ✓ texto"
        line = re.sub(r"^\*\*\s*([\(\[]?[A-Ea-e]\s*[\)\].])\s*", r"\1 ✓ ", line)
        # S-177 (L20): fecha o negrito da alternativa ("**C) texto**"
        # deixava o "**" final grudado no texto da opcao)
        line = re.sub(r"\s*\*\*$", "", line) if re.match(r"^[A-Ea-e][\)\]] ✓ ", line) else line
        # bullets antes da alternativa: "• A) ..." / "- (A) ..."
        # (S-177: o hifen prometido no comentario faltava na regex)
        line = re.sub(r"^[•\*·\-]\s*(?=[\(\[]?[A-Ea-e]\s*[\)\]])", "", line)
        qm = _Q_FORMS.match(line)
        if qm and not _MATRIX_LINE.match(line):  # "Q001: B" é gabarito, não questão
            line = f"QUESTÃO {int(qm.group(1))}{line[qm.end():]}"
        out.extend(_fix_options(line))
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
