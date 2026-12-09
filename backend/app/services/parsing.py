"""Converte o texto extraído de um simulado em questões estruturadas.

Reconhece:
  * cabeçalhos "QUESTÃO 001 | Disciplina - Tópico" (ou "Questão 1.", "1)", etc.)
  * alternativas A) … E)
  * gabarito em matriz ("Q001: B"), em tabela ("1 - B") ou inline ("Gabarito: B")
  * seção de comentários que repete "QUESTÃO 001 - … | GABARITO: B" + "Gabarito: B. texto…"
"""
import re
from collections import Counter

LETTERS = "ABCDE"
Q_KW = re.compile(r"^\s*QUEST[ÃA]O\s+(\d{1,3})\s*([\.\)\-–—:\|]|$)\s*(.*)$", re.IGNORECASE)
Q_PLAIN = re.compile(r"^\s*(\d{1,3})\s*([\.\)\-–—:\|]|$)\s*(.*)$")
OPT_START = re.compile(r"^\s*\(?([A-Ea-e])\s*[\)\.\-–—]\s*(.*)$")
ANSWER_INLINE = re.compile(
    r"(?:gabarito|resposta(?:\s+correta)?|alternativa\s+correta)\s*[:\-–—]?\s*(?:letra\s*|alternativa\s*)?\(?([A-E])\)?(?![A-Za-zÀ-ú])",
    re.IGNORECASE,
)
HEADER_ANSWER = re.compile(r"GABARITO\s*[:\-–—]\s*\(?([A-E])\)?(?![A-Za-zÀ-ú])", re.IGNORECASE)
MATRIX = re.compile(r"\bQ\s*(\d{1,3})\s*[:\-–—]\s*([A-E])\b")
EXPL_START = re.compile(r"^\s*(?:coment[aá]rio|justificativa|explica[cç][aã]o|fundamenta[cç][aã]o)\s*(?:do\s+gabarito)?\s*[:\-–—]\s*(.*)$", re.IGNORECASE)
GAB_HEADING = re.compile(r"^\s*(?:folha\s+de\s+)?(?:gabarito|respostas)\b[^\n]{0,40}$", re.IGNORECASE)
PART = "\x00PART"
LAW_RE = re.compile(
    r"\bArt(?:igo)?s?\.?\s*\d+[A-Za-zºo°\-]*(?:\s*,?\s*(?:§\s*\d+[ºo°]?|caput|inciso\s+[IVXLC]+|par[áa]grafo\s+[úu]nico))*"
    r"(?:\s*(?:da|do|de)\s+(?:CF/88|CF|CDC|ADCT|CPC|CPP|CP|CLT|ECA|LINDB|LC\s*[\d/\.]+|Lei\s*(?:n[ºo°.]?\s*)?[\d\./]+|Constitui[cç][aã]o\s+Federal(?:\s+de\s+1988)?))?",
    re.IGNORECASE,
)


def _clean(text: str) -> list[str]:
    text = text.replace("\r", "\n").replace("\x0c", "\n").replace("\u00ad", "")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in text.split("\n")]
    freq = Counter(l for l in lines if l)
    out = []
    for l in lines:
        if re.fullmatch(r"(?:p[áa]gina|p[áa]g\.?)\s*\d+(?:\s*(?:de|/)\s*\d+)?", l, re.IGNORECASE):
            continue
        if re.search(r"\bP[áa]gina\s+\d+\s*$", l):  # rodapé "... Página 12"
            continue
        if l and freq[l] >= 8 and len(l) < 140 and l.isupper() and not OPT_START.match(l):
            continue  # cabeçalho repetido em todas as páginas
        if re.match(r"^\(?QUEST[ÕO]ES\s+\d+\s+A\s+\d+\)?$", l, re.IGNORECASE):
            continue
        if re.match(r"^PARTE\s+[IVX]+\b", l):
            out.append(PART)  # marca fim de seção
            continue
        out.append(l)
    return out


def _is_heading(line: str) -> bool:
    if not (6 <= len(line) <= 70) or not line.isupper():
        return False
    if re.search(r"[\)\?:;]|^\d|QUEST[ÃA]O|GABARITO|COMENT", line):
        return False
    return len(line.split()) >= 2 or len(line) >= 8


def _gabarito_table(lines: list[str]) -> dict[int, str]:
    for i in range(len(lines) - 1, -1, -1):
        if not GAB_HEADING.match(lines[i]):
            continue
        region = []
        for l in lines[i + 1:]:
            if len(l) > 60:
                break
            region.append(l)
        pairs = re.findall(r"(\d{1,3})\s*[\-–—\.\):]*\s*([A-E])\b", " ".join(region))
        if len(pairs) >= 5:
            return {int(n): l for n, l in pairs}
    return {}


def _sequence(lines: list[str], pattern: re.Pattern, begin: int = 0) -> list[tuple[int, int, str, str]]:
    """Linhas de início de questão em sequência estrita 1, 2, 3… -> (linha, nº, separador, resto)."""
    out, expected = [], 1
    for idx in range(begin, len(lines)):
        m = pattern.match(lines[idx])
        if m and int(m.group(1)) == expected:
            out.append((idx, expected, m.group(2), m.group(3)))
            expected += 1
    return out


def _split_header(rest: str) -> tuple[str, str]:
    rest = rest.strip()
    if " - " in rest:
        subject, topic = rest.split(" - ", 1)
        return subject.strip(), topic.strip()
    return rest, rest


def parse_questions(text: str) -> dict:
    lines = _clean(text)
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}

    starts = _sequence(lines, Q_KW)
    if len(starts) < 3:
        starts = _sequence(lines, Q_PLAIN)
    if len(starts) < 3:
        return empty

    # segunda sequência (seção de comentários que recomeça em "QUESTÃO 1")
    comments: dict[int, dict] = {}
    seq2 = _sequence(lines, Q_KW, begin=starts[-1][0] + 1)
    if len(seq2) >= max(3, len(starts) // 2):
        for k, (idx, number, _sep, rest) in enumerate(seq2):
            end = seq2[k + 1][0] if k + 1 < len(seq2) else len(lines)
            blk = [l for l in lines[idx + 1:end] if l and l != PART]
            joined = " ".join(blk)
            hm = HEADER_ANSWER.search(rest) or ANSWER_INLINE.search(joined[:80])
            expl = joined
            am = ANSWER_INLINE.match(expl)
            if am:
                expl = expl[am.end():]
            comments[number] = {"correct": hm.group(1).upper() if hm else None, "explanation": expl.lstrip(" .:-–—").strip()}
        first_comment_idx = seq2[0][0]
    else:
        first_comment_idx = len(lines)

    matrix = {int(n): l.upper() for n, l in MATRIX.findall("\n".join(lines))}
    table = _gabarito_table(lines) if not matrix else {}

    subject, topic = "Não classificada", "Não classificado"
    for line in lines[:starts[0][0]]:
        if _is_heading(line):
            subject = topic = line.title()

    questions = []
    for k, (idx, number, sep, first) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else first_comment_idx
        raw = ([first] if first else []) + lines[idx + 1:end]
        if sep == "|" and first:  # "QUESTÃO 001 | Disciplina - Tópico"
            subject, topic = _split_header(first)
            raw = raw[1:]

        stmt, opts, expl = [], {}, []
        cur, want = "stmt", 0
        trailing_heading = None
        for line in raw:
            if line == PART:
                break
            if not line:
                continue
            em = EXPL_START.match(line)
            if em and (opts or stmt):
                cur = "expl"
                if em.group(1):
                    expl.append(em.group(1))
                continue
            om = OPT_START.match(line)
            if cur != "expl" and om and want < 5 and om.group(1).upper() == LETTERS[want]:
                cur = LETTERS[want]
                opts[cur] = [om.group(2)]
                want += 1
                continue
            if cur == "stmt":
                stmt.append(line)
            elif cur == "expl":
                expl.append(line)
            elif _is_heading(line) and want >= 4:
                trailing_heading = line.title()
            elif ANSWER_INLINE.match(line) and len(line) < 60:
                pass
            else:
                opts[cur].append(line)

        if len(opts) < 4 or not stmt:
            if trailing_heading:
                subject = topic = trailing_heading
            continue

        inline = None
        explanation = " ".join(expl).strip()
        if explanation:
            am = ANSWER_INLINE.match(explanation)
            if am:
                inline = am.group(1).upper()
                explanation = explanation[am.end():].lstrip(" .:-–—").strip()
        c = comments.get(number, {})
        correct = c.get("correct") or matrix.get(number) or table.get(number) or inline
        explanation = c.get("explanation") or explanation
        law = LAW_RE.search(explanation)
        questions.append({
            "number": number,
            "subject": subject,
            "topic": topic,
            "statement": " ".join(stmt).strip(),
            "options": {L: " ".join(opts.get(L, [])).strip() for L in LETTERS},
            "correct": correct,
            "explanation": explanation,
            "legal_basis": law.group(0).strip() if law else "",
        })
        if trailing_heading:
            subject = topic = trailing_heading

    return {
        "questions": questions,
        "found": len(questions),
        "with_answer": sum(1 for q in questions if q["correct"]),
        "with_explanation": sum(1 for q in questions if q["explanation"]),
    }
