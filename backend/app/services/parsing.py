"""Converte o texto extraído de um simulado em questões estruturadas.

Heurístico: reconhece questões numeradas em sequência (1, 2, 3...), alternativas
A–E, gabarito inline ("Gabarito: C"), gabarito em tabela no fim do arquivo
("1-C 2-B ...") e comentários ("Comentário: ...").
"""
import re
from collections import Counter

LETTERS = "ABCDE"
Q_START = re.compile(r"^\s*(?:QUEST[ÃA]O\s+)?(\d{1,3})\s*(?:[\.\)\-–—:]|$)\s*(.*)$", re.IGNORECASE)
OPT_START = re.compile(r"^\s*\(?([A-Ea-e])\s*[\)\.\-–—]\s*(.*)$")
ANSWER_INLINE = re.compile(
    r"(?:gabarito|resposta(?:\s+correta)?|alternativa\s+correta)\s*[:\-–—]?\s*(?:letra\s*|alternativa\s*)?\(?([A-E])\)?(?![A-Za-zÀ-ú])",
    re.IGNORECASE,
)
ANSWER_GLOBAL = re.compile(
    r"(?:quest[ãa]o\s*)?(\d{1,3})\s*[\.\-–—:\)]?\s*(?:gabarito|resposta(?:\s+correta)?)\s*[:\-–—]?\s*\(?([A-E])\)?(?![A-Za-zÀ-ú])",
    re.IGNORECASE,
)
EXPL_START = re.compile(r"^\s*(?:coment[aá]rio|justificativa|explica[cç][aã]o|fundamenta[cç][aã]o)\s*(?:do\s+gabarito)?\s*[:\-–—]?\s*(.*)$", re.IGNORECASE)
GAB_HEADING = re.compile(r"^\s*(?:folha\s+de\s+)?(?:gabarito|respostas)\b[^\n]{0,40}$", re.IGNORECASE)
LAW_RE = re.compile(r"(Constitui[cç][aã]o\s+Federal[^.;\n]{0,60}|\bart(?:igo)?\.?\s*\d+[^.;\n]{0,60}|Lei\s+(?:n[ºo°.]?\s*)?[\d\.]+[^.;\n]{0,50})", re.IGNORECASE)


def _clean(text: str) -> list[str]:
    text = text.replace("\r", "\n").replace("\x0c", "\n").replace("\u00ad", "")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in text.split("\n")]
    freq = Counter(l for l in lines if l)
    out = []
    for l in lines:
        if re.fullmatch(r"(?:p[áa]gina|p[áa]g\.?)\s*\d+(?:\s*(?:de|/)\s*\d+)?", l, re.IGNORECASE):
            continue
        if l and freq[l] >= 8 and len(l) < 120 and not OPT_START.match(l) and not Q_START.match(l):
            continue  # cabeçalho/rodapé repetido
        out.append(l)
    return out


def _is_heading(line: str) -> bool:
    if not (6 <= len(line) <= 70) or not line.isupper():
        return False
    if re.search(r"[\)\?:;]|^\d|QUEST[ÃA]O|GABARITO|COMENT", line):
        return False
    return len(line.split()) >= 2 or len(line) >= 8


def _gabarito_table(lines: list[str]) -> tuple[dict[int, str], int | None]:
    """Procura uma seção final de gabarito em tabela. Retorna (mapa, índice da linha do título)."""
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
            return {int(n): l for n, l in pairs}, i
    return {}, None


def parse_questions(text: str) -> dict:
    lines = _clean(text)
    answer_map, gab_idx = _gabarito_table(lines)
    body = lines[:gab_idx] if gab_idx is not None else lines

    # 1) inícios de questão em sequência estrita
    starts, expected = [], 1
    for idx, line in enumerate(body):
        m = Q_START.match(line)
        if m and int(m.group(1)) == expected:
            starts.append((idx, expected, m.group(2)))
            expected += 1
    if len(starts) < 3:
        return {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}

    subject = "Não classificada"
    for line in body[:starts[0][0]]:
        if _is_heading(line):
            subject = line.title()
    questions = []
    for k, (idx, number, first) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(body)
        block = ([first] if first else []) + body[idx + 1:end]

        # separa enunciado / alternativas / comentário
        stmt, opts, expl = [], {}, []
        cur, want = "stmt", 0
        trailing_heading = None
        for line in block:
            if not line:
                continue
            em = EXPL_START.match(line)
            if em and (opts or stmt):
                cur = "expl"
                if em.group(1):
                    expl.append(em.group(1))
                continue
            om = OPT_START.match(line)
            if cur != "expl" and om and om.group(1).upper() == (LETTERS[want] if want < 5 else "?"):
                cur = LETTERS[want]
                opts[cur] = [om.group(2)]
                want += 1
                continue
            if cur == "stmt":
                stmt.append(line)
            elif cur == "expl":
                expl.append(line)
            else:
                if _is_heading(line) and want >= 4:
                    trailing_heading = line.title()
                elif ANSWER_INLINE.match(line) and len(line) < 60:
                    pass
                else:
                    opts[cur].append(line)

        if len(opts) < 4:
            continue
        inline = None
        joined_block = "\n".join(block)
        am = ANSWER_INLINE.search(joined_block)
        if am:
            inline = am.group(1).upper()
        explanation = " ".join(expl).strip()
        if inline:
            explanation = ANSWER_INLINE.sub("", explanation).strip(" .:-–—")
        law = LAW_RE.search(explanation)
        questions.append({
            "number": number,
            "subject": subject,
            "topic": subject,
            "statement": " ".join(stmt).strip(),
            "options": {L: " ".join(opts.get(L, [])).strip() for L in LETTERS},
            "correct": inline,
            "explanation": explanation,
            "legal_basis": law.group(0).strip() if law else "",
        })
        if trailing_heading:
            subject = trailing_heading

    # 2) gabarito: tabela final > inline > referências "Questão N – Gabarito: X" em qualquer lugar
    global_map = {int(n): l.upper() for n, l in ANSWER_GLOBAL.findall("\n".join(lines))}
    for q in questions:
        q["correct"] = answer_map.get(q["number"]) or q["correct"] or global_map.get(q["number"])
    questions = [q for q in questions if q["statement"]]
    return {
        "questions": questions,
        "found": len(questions),
        "with_answer": sum(1 for q in questions if q["correct"]),
        "with_explanation": sum(1 for q in questions if q["explanation"]),
    }
