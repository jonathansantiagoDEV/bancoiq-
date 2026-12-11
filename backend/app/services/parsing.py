"""Converte o texto extraído (de qualquer arquivo) em questões padronizadas.

Saída de cada questão: número, disciplina, tópico, enunciado, alternativas A–E,
gabarito, comentário e base legal. Questões de Certo/Errado viram
A) Certo / B) Errado. Tudo que não é questão (capa, cabeçalho, rodapé, instruções)
é descartado.

Reconhece, entre outros:
  * "QUESTÃO 001 | Disciplina - Tópico", "Questão 5 (FCC - 2023)", "Q12.", "12)", "12 -"
  * numeração que não começa em 1, questões anuladas (pulos) e várias seções que recomeçam em 1
  * alternativas "A)", "(A)", "a)", "A -", inclusive várias na mesma linha
  * gabarito: "Gabarito: B", "Resposta: letra C", matriz "Q001: B", tabela "1-B 2-C",
    tabela em colunas (linha de números + linha de letras), seção de comentários
"""
import re
from collections import Counter

from .normalize import normalize_text
from .curadoria import is_label_lixo, disciplina_do_rotulo

LETTERS = "ABCDE"
Q_KW = re.compile(r"^\s*QUEST[ÃA]O\s+(\d{1,4})(?!\d)\s*(?:[º°]|(?-i:o)(?![A-Za-zÀ-ú]))?\s*([\.\)\-–—:\|]?)\s*(.*)$", re.IGNORECASE)
Q_PLAIN = re.compile(r"^\s*(\d{1,3})\s*([\.\)\-–—:\|])\s*(.*)$")
Q_SPACE = re.compile(r"^\s*(\d{1,3})()\s+([A-ZÀ-Ú].{15,})$")
OPT_START = re.compile(r"^\s*\(?([A-Ea-e])\s*[\)\.\-–—]\s*(.*)$")
ANS_TOKEN = r"(CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|CERTA|[A-E])"
ANSWER_INLINE = re.compile(
    r"(?:gabarito(?:\s+oficial)?|resposta(?:\s+correta)?|alternativa\s+correta)\s*[:\-–—]?\s*(?:[ée]\s+)?(?:a\s+)?(?:letra\s*|alternativa\s*|op[cç][aã]o\s*)?\(?"
    + ANS_TOKEN + r"\)?(?![A-Za-zÀ-ú])",
    re.IGNORECASE,
)
ANSWER_NULL = re.compile(r"^\s*(?:gabarito|resposta)\s*[:\-–—]?\s*(?:X|\*|anulada|sem\s+gabarito|nula)\b", re.IGNORECASE)
HEADER_ANSWER = re.compile(r"GABARITO\s*[:\-–—]\s*\(?" + ANS_TOKEN + r"\)?(?![A-Za-zÀ-ú])", re.IGNORECASE)
MATRIX = re.compile(r"\bQ\s*(\d{1,4})\s*[:\-–—]\s*([A-E])\b")
EXPL_START = re.compile(r"^\s*(?:coment[aá]rios?|justificativa|explica[cç][aã]o|fundamenta[cç][aã]o|resolu[cç][aã]o)\s*(?:do\s+gabarito|da\s+quest[aã]o)?\s*[:\-–—]\s*(.*)$", re.IGNORECASE)
GAB_HEADING = re.compile(
    r"^\s*(?:folha\s+de\s+|quadro\s+de\s+|chave\s+de\s+)?(?:gabarito|respostas)"
    r"(?:\s+(?:oficial|definitivo|preliminar|da\s+prova|das\s+quest[õo]es|final))*\s*:?\s*$",
    re.IGNORECASE,
)
PART = "\x00PART"
LAW_RE = re.compile(
    r"\bArt(?:igo)?s?\.?\s*\d+[A-Za-zºo°\-]*(?:\s*,?\s*(?:§\s*\d+[ºo°]?|caput|inciso\s+[IVXLC]+|par[áa]grafo\s+[úu]nico))*"
    r"(?:\s*(?:da|do|de)\s+(?:CF/88|CF|CDC|ADCT|CPC|CPP|CP|CLT|ECA|LINDB|LC\s*[\d/\.]+|Lei\s*(?:n[ºo°.]?\s*)?[\d\./]+|Constitui[cç][aã]o\s+Federal(?:\s+de\s+1988)?))?",
    re.IGNORECASE,
)
NOISE = re.compile(
    r"^(?:www\.|https?://|\S+@\S+\.\S+$|todos os direitos reservados|material (?:de uso )?exclusivo|"
    r"(?:p[áa]gina|p[áa]g\.?)\s*\d+(?:\s*(?:de|/)\s*\d+)?$|\d+\s*/\s*\d+$|-\s*\d+\s*-$)",
    re.IGNORECASE,
)


def _answer_value(tok: str | None) -> str | None:
    """Normaliza o gabarito: letra A–E, ou 'CERTO'/'ERRADO'."""
    if not tok:
        return None
    t = tok.strip().upper()
    if t in ("CERTO", "CERTA", "CORRETO"):
        return "CERTO"
    if t in ("ERRADO", "ERRADA", "INCORRETO"):
        return "ERRADO"
    return t if t in LETTERS else None


# ---------------------------------------------------------------- limpeza
def _clean(text: str) -> list[str]:
    lines = [l.strip() for l in normalize_text(text).split("\n")]
    freq = Counter(l for l in lines if l)
    out = []
    for l in lines:
        if l and NOISE.match(l):
            continue
        pm = re.search(r"\bP[áa]gina\s+\d+(?:\s*(?:de|/)\s*\d+)?\s*$", l)  # rodapé "... Página 12"
        if pm:
            if not OPT_START.match(l):
                continue
            # alternativa com o rodapé grudado: fica só a alternativa
            from .curadoria import limpar_campo
            l = limpar_campo(l[:pm.start()])
            if not l:
                continue
        # cabeçalho/rodapé repetido em várias páginas
        if l and freq[l] >= 4 and len(l) < 140 and not OPT_START.match(l) and not Q_KW.match(l) \
                and not re.fullmatch(r"[A-E]\)?|CERTO|ERRADO", l, re.IGNORECASE) \
                and l.isupper() and len(l) >= 8:
            continue
        if re.match(r"^\(?QUEST[ÕO]ES\s+\d+\s+A\s+\d+\)?$", l, re.IGNORECASE):
            continue
        if re.match(r"^PARTE\s+[IVX]+\b", l):
            out.append(PART)
            continue
        out.append(l)
    return out


def _is_heading(line: str) -> bool:
    if not (6 <= len(line) <= 70) or not line.isupper():
        return False
    if re.search(r"[\)\?:;]|^\d|QUEST[ÃA]O|GABARITO|COMENT|^[A-E]\s", line):
        return False
    return len(line.split()) >= 2 or len(line) >= 8


# ---------------------------------------------------------------- gabaritos separados
def _gabarito_tables(lines: list[str], begin: int) -> dict[int, str]:
    """Tabelas de gabarito depois de um título 'GABARITO' (formato 1-B 2-C… ou em colunas)."""
    result: dict[int, str] = {}
    for i in range(begin, len(lines)):
        if not GAB_HEADING.match(lines[i]):
            continue
        region = []
        for l in lines[i + 1:i + 400]:
            if len(l) > 90 or l == PART or Q_KW.match(l):
                break
            region.append(l)
        flat = " ".join(region)
        pairs = re.findall(r"\b(\d{1,4})\s*[\-–—\.\):=]*\s*" + ANS_TOKEN + r"(?![A-Za-zÀ-ú])", flat, re.IGNORECASE)
        cols = _column_pairs(region)
        found = cols if len(cols) > len(pairs) else {int(n): _answer_value(a) for n, a in pairs}
        if len(found) >= 3:
            result.update({k: v for k, v in found.items() if v})
    return result


def _column_pairs(region: list[str]) -> dict[int, str]:
    """Gabarito em colunas: uma linha só de números e, logo abaixo, uma linha só de letras."""
    out: dict[int, str] = {}
    for a, b in zip(region, region[1:]):
        a2 = re.sub(r"^(?:quest[õo]es?|n[ºo°]|q)\s*[:|]?", "", a, flags=re.IGNORECASE).strip(" |")
        b2 = re.sub(r"^(?:gabarito|resposta|resp\.?)\s*[:|]?", "", b, flags=re.IGNORECASE).strip(" |")
        nums = re.findall(r"\d{1,4}", a2)
        lets = re.findall(r"(?<![A-Za-z])(CERTO|ERRADO|[A-EX\*])(?![A-Za-z])", b2, re.IGNORECASE)
        if len(nums) >= 3 and len(nums) == len(lets) and re.fullmatch(r"[\d\s|]+", a2) and re.fullmatch(r"[\sA-EXa-ex\*|CERTODcertod]+", b2):
            for n, l in zip(nums, lets):
                v = _answer_value(l)
                if v:
                    out[int(n)] = v
    return out


# ---------------------------------------------------------------- inícios de questão
def _candidates(lines: list[str], pattern: re.Pattern, stop: int) -> list[tuple[int, int, str, str]]:
    out = []
    for idx in range(min(stop, len(lines))):
        m = pattern.match(lines[idx])
        if m:
            out.append((idx, int(m.group(1)), m.group(2) or "", m.group(3) or ""))
    return out


def _chains(cands, max_gap: int) -> list[list[tuple]]:
    """Agrupa os candidatos em sequências crescentes (n, n+1, …). Aceita pulos pequenos
    (questão anulada) e várias seções que recomeçam a numeração."""
    chains: list[list[tuple]] = []
    for c in cands:
        target = None
        for ch in reversed(chains):
            if 0 < c[1] - ch[-1][1] <= max_gap:
                target = ch
                break
        if target is not None:
            target.append(c)
        else:
            chains.append([c])
    return chains


def _has_options(block: list[str]) -> bool:
    want = 0
    for l in block:
        m = OPT_START.match(l)
        if m and want < 5 and m.group(1).upper() == LETTERS[want]:
            want += 1
    return want >= 2


def _pick_question_starts(lines, cands, max_gap, answers_hint):
    chains = _chains(cands, max_gap)
    scored = []
    for ch in chains:
        ok = 0
        for k, (idx, *_r) in enumerate(ch):
            end = ch[k + 1][0] if k + 1 < len(ch) else min(len(lines), idx + 60)
            block = lines[idx:end]
            if _has_options(block) or (answers_hint(ch[k][1], block)):
                ok += 1
        scored.append((ok, len(ch), ch))
    scored.sort(key=lambda s: (-s[0], -s[1], s[2][0][0]))
    accepted, covered = [], []
    rejected = []
    for ok, n, ch in scored:
        if ok == 0 or ok / n < 0.5:
            rejected.append(ch)
            continue
        kept = [c for c in ch if not any(a < c[0] < b for a, b in covered)]
        if not kept:
            continue
        for k, c in enumerate(kept):
            covered.append((c[0], kept[k + 1][0] if k + 1 < len(kept) else c[0] + 1))
        accepted.append(kept)
    return accepted, rejected


def _split_header(rest: str) -> tuple[str, str]:
    rest = rest.strip()
    if " - " in rest:
        subject, topic = rest.split(" - ", 1)
        return subject.strip(), topic.strip()
    return rest, rest


# ---------------------------------------------------------------- principal
def parse_questions(text: str) -> dict:
    lines = _clean(text or "")
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    if not lines:
        return empty
    best = empty
    for pattern, max_gap in ((Q_KW, 3), (Q_PLAIN, 1), (Q_SPACE, 1)):
        if pattern is Q_SPACE and best["found"]:
            break
        res = _parse_with(lines, pattern, max_gap)
        if res["found"] > best["found"] or (res["found"] == best["found"] and res["with_answer"] > best["with_answer"]):
            best = res
        if pattern is Q_KW and res["found"] >= 3:
            break
    return best


def _parse_with(lines: list[str], pattern: re.Pattern, max_gap: int) -> dict:
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    # tabelas de gabarito ficam no fim: questões "numeradas" dentro delas não contam
    gab_idx = next((i for i in range(len(lines)) if GAB_HEADING.match(lines[i])
                    and re.search(r"\d", " ".join(lines[i + 1:i + 4]))), len(lines))
    stop = gab_idx if pattern is not Q_KW else len(lines)
    cands = _candidates(lines, pattern, stop)
    if not cands:
        return empty

    pre_table = _gabarito_tables(lines, 0)
    ce_table = len(pre_table) >= 3 and set(pre_table.values()) <= {"C", "E", "CERTO", "ERRADO"}

    def ce_hint(num, block):  # item de Certo/Errado (gabarito ao lado ou em tabela só de C/E)
        joined = " ".join(block[:40])
        if len(joined) <= 30:
            return False
        if ce_table and num in pre_table:
            return True
        m = ANSWER_INLINE.search(joined)
        return bool(m and _answer_value(m.group(1)) in ("CERTO", "ERRADO"))

    accepted, rejected = _pick_question_starts(lines, cands, max_gap, ce_hint)
    if not accepted:
        return empty
    starts = sorted((c for ch in accepted for c in ch), key=lambda c: c[0])
    chain_of = {c[0]: i for i, ch in enumerate(accepted) for c in ch}

    # seção de comentários: sequência "QUESTÃO n" sem alternativas, depois das questões
    comments: dict[tuple[int, int], dict] = {}
    comment_starts: list[int] = []
    if pattern is Q_KW:
        last_q = starts[-1][0]
        for ch in rejected:
            if ch[0][0] > last_q and len(ch) >= max(3, len(starts) // 3):
                for k, (idx, number, _sep, rest) in enumerate(ch):
                    end = ch[k + 1][0] if k + 1 < len(ch) else len(lines)
                    blk = [l for l in lines[idx + 1:end] if l and l != PART]
                    joined = " ".join(blk)
                    hm = HEADER_ANSWER.search(rest) or ANSWER_INLINE.search(joined[:80])
                    expl = joined
                    am = ANSWER_INLINE.match(expl)
                    if am:
                        expl = expl[am.end():]
                    comments.setdefault((0, number), {"correct": _answer_value(hm.group(1)) if hm else None,
                                                      "explanation": expl.lstrip(" .:-–—").strip()})
                    comment_starts.append(idx)
    boundaries = sorted({s[0] for s in starts} | set(comment_starts) | ({gab_idx} if gab_idx < len(lines) else set()))

    numbers = [s[1] for s in starts]
    unique_numbers = len(numbers) == len(set(numbers))
    matrix = {int(n): l.upper() for n, l in MATRIX.findall("\n".join(lines))} if unique_numbers else {}
    table = _gabarito_tables(lines, starts[0][0]) if unique_numbers and not matrix else {}

    subject, topic = "Não classificada", "Não classificado"
    for line in lines[:starts[0][0]]:
        if _is_heading(line) and not is_label_lixo(line):  # título de simulado/duração não vira disciplina
            subject = topic = line.title()

    questions = []
    for idx, number, sep, first in starts:
        end = next((b for b in boundaries if b > idx), len(lines))
        raw = ([first] if first else []) + lines[idx + 1:end]
        if sep == "|" and first:  # "QUESTÃO 001 | Disciplina - Tópico"
            subject, topic = _split_header(first)
            raw = raw[1:]

        stmt, opts, expl = [], {}, []
        cur, want = "stmt", 0
        trailing_heading = None
        inline = None
        for line in raw:
            if line == PART:
                break
            if not line:
                continue
            if _is_heading(line) and is_label_lixo(line):
                continue  # cabeçalho/rodapé do PDF no meio da questão: descarta
            em = EXPL_START.match(line)
            if em and (opts or stmt):
                cur = "expl"
                if em.group(1):
                    expl.append(em.group(1))
                continue
            if ANSWER_NULL.match(line) and len(line) < 60:
                continue  # questão anulada / sem gabarito
            am = ANSWER_INLINE.match(line)
            if am and len(line) < 80 and cur != "expl" and (opts or len(" ".join(stmt)) > 30):
                inline = inline or _answer_value(am.group(1))
                rest_line = line[am.end():].lstrip(" .:-–—)").strip()
                if rest_line:
                    cur = "expl"
                    expl.append(rest_line)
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
            elif _is_heading(line) and want >= 2:
                if disciplina_do_rotulo(line):  # só vira disciplina se for uma matéria de verdade
                    trailing_heading = line.title()
            else:
                opts[cur].append(line)

        statement = " ".join(stmt).strip()
        explanation = " ".join(expl).strip()
        if explanation:
            am = ANSWER_INLINE.match(explanation)
            if am:
                inline = inline or _answer_value(am.group(1))
                explanation = explanation[am.end():].lstrip(" .:-–—").strip()
        chain_no = chain_of.get(idx, 0)
        c = comments.get((chain_no, number), {}) if chain_no == 0 else {}
        correct = c.get("correct") or matrix.get(number) or table.get(number) or inline
        explanation = c.get("explanation") or explanation

        options = {L: " ".join(opts.get(L, [])).strip() for L in LETTERS}
        n_opts = sum(1 for v in options.values() if v)
        if n_opts < 2:
            # Certo/Errado: enunciado sem alternativas e gabarito C/E/Certo/Errado
            ce = {"C": "CERTO", "E": "ERRADO"}.get(correct or "", correct)
            if ce in ("CERTO", "ERRADO") and len(statement) >= 20:
                options = {"A": "Certo", "B": "Errado", "C": "", "D": "", "E": ""}
                correct = "A" if ce == "CERTO" else "B"
            else:
                if trailing_heading:
                    subject = topic = trailing_heading
                continue
        elif correct in ("CERTO", "ERRADO"):
            correct = None
        if not statement:
            continue
        if correct and not options.get(correct):
            correct = None  # gabarito aponta para alternativa que não existe

        law = LAW_RE.search(explanation)
        questions.append({
            "number": number,
            "subject": subject[:120],
            "topic": topic[:160],
            "statement": statement,
            "options": options,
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
