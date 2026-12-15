"""Questões inéditas geradas a partir de artigos selecionados da lei seca.

A IA (Gemini/Claude, mesma chave da leitura de arquivos) recebe SOMENTE o texto
dos artigos/trechos selecionados e cria questões padrão FCC sobre eles.
Não entram no acervo nem no progresso: é sessão de treino separada, rotulada
como inédita gerada dos artigos, nunca oficial.
"""
from __future__ import annotations

import random
import re
from concurrent.futures import ThreadPoolExecutor

from . import ai_extract

ART_RE = re.compile(r"^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b")
HEAD_RE = re.compile(r"^(PARTE|LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|ATO DAS DISPOSI|DISPOSI[ÇC][ÕO]ES)\b", re.I)
ROMAN = re.compile(r"^(M{0,3})(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")

SYSTEM = """Você cria questões inéditas de concurso no padrão da banca FCC (nível médio/técnico),
SOMENTE sobre o texto de lei fornecido pelo usuário (artigos selecionados).

Regras:
1. Use apenas o conteúdo do texto fornecido. Nunca invente artigo, inciso, prazo ou regra
   que não esteja nele. Se um tema não está no texto, não pergunte sobre ele.
2. Cada questão: enunciado claro (misture caso concreto curto e pergunta direta sobre a lei),
   5 alternativas (A a E), uma única correta defensável pelo texto.
3. Distratores plausíveis no estilo FCC: palavra trocada, exceção omitida, número/prazo seco
   alterado, troca de papéis entre órgãos/pessoas, meio-verdade. Nada de alternativa absurda.
4. "explanation": comentário fundamentado citando o artigo e, quando houver, inciso/parágrafo
   do texto fornecido, e por que a principal alternativa errada falha.
5. "artigo": o artigo do texto em que a questão se baseia (ex.: "art. 37" ou "art. 5º, XXIII").
6. Varie os pontos cobrados dentro dos artigos; não repita a mesma regra em duas questões.
7. Não copie questões de provas reais; são questões novas sobre o texto.

Responda APENAS com JSON válido, sem texto antes ou depois, sem ```:
{"questions":[{"statement":"...","options":{"A":"...","B":"...","C":"...","D":"...","E":"..."},
"answer":"B","explanation":"...","artigo":"art. 37"}]}"""


def _is_adct_heading(line: str) -> bool:
    t = line.strip()
    return bool(re.match(r"^ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS\b", t)) and t == t.upper()


def split_articles(text: str) -> list[dict]:
    blocks, cur, adct = [], None, False
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if _is_adct_heading(line):
            adct, cur = True, None
        m = ART_RE.match(line)
        if not m and line.strip() == "Art." and i + 1 < len(lines):
            m = re.match(r"^(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b", lines[i + 1])
        if m:
            cur = {"num": int(m.group(1)), "suffix": (m.group(2) or "").upper(),
                   "adct": adct, "lines": [line]}
            blocks.append(cur)
        elif HEAD_RE.match(line):
            cur = None
        elif cur is not None:
            cur["lines"].append(line)
    return blocks


def _segmentize(items: list[str]) -> list[dict]:
    segs = [{"kind": "caput", "id": None, "pai": None, "start": 0, "end": len(items)}]
    par_atual = inc_atual = None
    for i, line in enumerate(items):
        if i == 0:
            continue
        kind = id_ = pai = None
        m = re.match(r"^§\s*(\d+)", line)
        if m:
            kind, id_, par_atual, inc_atual = "paragrafo", str(int(m.group(1))), str(int(m.group(1))), None
        elif re.match(r"^Par[áa]grafo [úu]nico", line, re.I):
            kind, id_, par_atual, inc_atual = "paragrafo", "unico", "único", None
        elif (m := re.match(r"^([IVXLC]+)\s*[-–—.]\s", line)) and ROMAN.match(m.group(1)):
            kind, id_, pai, inc_atual = "inciso", m.group(1).upper(), par_atual, m.group(1).upper()
        elif m := re.match(r"^([a-z])\)\s", line):
            kind, id_, pai = "alinea", m.group(1), inc_atual or par_atual
        if kind:
            segs[-1]["end"] = i
            segs.append({"kind": kind, "id": id_, "pai": pai, "start": i, "end": len(items)})
    return segs


def _parse_selection(selection: str) -> list[dict]:
    """Aceita "5, 37", "5-10", "5-A", "ADCT 10", "5 XXIII", "5 caput", "37 §6", "134 §§", "5 incisos"."""
    keys: list[dict] = []
    by_id: dict[str, dict] = {}
    cur = None
    adct_pending = False
    expect = None
    last_parte = None

    def get_key(num, suffix, adct):
        kid = f"{'A' if adct else 'C'}{num}{suffix}"
        if kid not in by_id:
            by_id[kid] = {"num": num, "suffix": suffix, "adct": adct, "partes": None}
            keys.append(by_id[kid])
        return by_id[kid]

    def add_parte(parte):
        nonlocal last_parte
        if cur is None:
            return
        if cur["partes"] is None:
            cur["partes"] = []
        if (parte["kind"] in ("alinea", "inciso") and not parte.get("pai") and last_parte
                and ((parte["kind"] == "alinea" and last_parte["kind"] in ("inciso", "paragrafo"))
                     or (parte["kind"] == "inciso" and last_parte["kind"] == "paragrafo"))):
            parte["pai"] = last_parte["id"] if last_parte["kind"] == "inciso" else (
                "único" if last_parte["id"] == "unico" else last_parte["id"])
            cur["partes"] = [p for p in cur["partes"] if p is not last_parte]
        if parte not in cur["partes"]:
            cur["partes"].append(parte)
        last_parte = parte

    tokens = re.sub(r"§§", " \x01 ", selection)
    tokens = re.sub(r"§\s*(?=\d)", " § ", tokens).replace("§", " § ").replace("\x01", "§§")
    tokens = re.sub(r"([,;+])", r" \1 ", tokens).replace("º", "").replace("°", "")
    for t in tokens.split():
        low = t.lower()
        if t in ",;+" or low == "e":
            last_parte, expect = None, None
            continue
        if re.match(r"^art(igos?)?\.?$", low):
            last_parte = None
            continue
        if low == "adct":
            adct_pending, last_parte = True, None
            continue
        if low == "caput":
            add_parte({"kind": "caput", "id": None, "pai": None}); expect = None; continue
        if low == "incisos":
            add_parte({"kind": "incisos", "id": None, "pai": None}); continue
        if low in ("paragrafos", "parágrafos") or t == "§§":
            add_parte({"kind": "paragrafos", "id": None, "pai": None}); continue
        if t == "§" or low in ("paragrafo", "parágrafo"):
            expect = "paragrafo"; continue
        if low in ("unico", "único") and expect == "paragrafo":
            add_parte({"kind": "paragrafo", "id": "unico", "pai": None}); expect = None; continue
        if expect == "paragrafo":
            expect = None
            if t.isdigit():
                add_parte({"kind": "paragrafo", "id": str(int(t)), "pai": None})
            continue
        if m := re.match(r"^(\d+)-(\d+)$", t):
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b and b - a <= 60:
                for n in range(a, b + 1):
                    cur = get_key(n, "", adct_pending)
            adct_pending, last_parte = False, None
            continue
        if m := re.match(r"^(\d+)(?:-?([A-Za-z]{1,2}))?$", t):
            cur = get_key(int(m.group(1)), (m.group(2) or "").upper(), adct_pending)
            adct_pending, last_parte = False, None
            continue
        if cur is not None and ROMAN.match(t.upper()) and (t.isupper() or len(t) > 1):
            add_parte({"kind": "inciso", "id": t.upper(), "pai": None})
            continue
        if cur is not None and re.match(r"^[a-z]$", t):
            add_parte({"kind": "alinea", "id": t, "pai": None})
    return keys


def _label(k: dict) -> str:
    base = f"{'ADCT ' if k['adct'] else ''}art. {k['num']}{'-' + k['suffix'] if k['suffix'] else 'º' if k['num'] <= 9 else ''}"
    if not k.get("partes"):
        return base
    nomes = []
    for p in k["partes"]:
        if p["kind"] == "caput":
            nomes.append("caput")
        elif p["kind"] == "inciso":
            nomes.append(p["id"])
        elif p["kind"] == "paragrafo":
            nomes.append("parágrafo único" if p["id"] == "unico" else f"§ {p['id']}º")
        elif p["kind"] == "alinea":
            nomes.append(f"alínea {p['id']}")
        else:
            nomes.append(p["kind"])
    return base + ", " + ", ".join(nomes)


def extract_selected(text: str, selection: str) -> tuple[str, list[str], list[str]]:
    """Texto só dos artigos/trechos selecionados + rótulos + não encontrados."""
    blocks = split_articles(text)
    parts, labels, missing = [], [], []
    for k in _parse_selection(selection):
        found = [b for b in blocks if b["num"] == k["num"] and b["suffix"] == k["suffix"] and b["adct"] == k["adct"]]
        if not found and not k["adct"]:
            found = [b for b in blocks if b["num"] == k["num"] and b["suffix"] == k["suffix"]]
        if not found:
            missing.append(_label(k))
            continue
        labels.append(_label(k))
        if not k.get("partes"):
            for b in found:
                parts.append("\n".join(b["lines"]))
            continue
        for b in found:
            segs = _segmentize(b["lines"])
            chosen: list[int] = []
            for p in k["partes"]:
                for i, s in enumerate(segs):
                    if p["kind"] == "caput" and i == 0:
                        chosen.append(i)
                    elif p["kind"] in ("incisos", "paragrafos") and s["kind"] == p["kind"][:-1]:
                        chosen.append(i)
                    elif s["kind"] == p["kind"] and s["id"] == p["id"] and (not p.get("pai") or s["pai"] == p["pai"]):
                        chosen.append(i)
                        # parágrafo/inciso leva os filhos seguintes
                        if p["kind"] in ("paragrafo", "inciso"):
                            j = i + 1
                            while j < len(segs) and segs[j]["kind"] not in ("paragrafo", "inciso"):
                                chosen.append(j); j += 1
            linhas = [f"[{_label(k)}]"]
            for i in sorted(set(chosen)):
                linhas.extend(b["lines"][segs[i]["start"]:segs[i]["end"]])
            if len(linhas) > 1:
                parts.append("\n".join(linhas))
    return "\n\n".join(parts), labels, missing


def _validar(raw, questions, seen, limite):
    for q in raw or []:
        statement = str(q.get("statement") or "").strip()
        options = q.get("options") or {}
        answer = str(q.get("answer") or "").strip().upper()
        explanation = str(q.get("explanation") or "").strip()
        artigo = str(q.get("artigo") or "").strip()
        opts = {L: str(options.get(L) or "").strip() for L in "ABCDE"}
        if not statement or answer not in "ABCDE" or not explanation:
            continue
        if any(not v for v in opts.values()) or len(set(opts.values())) < 5:
            continue
        key = re.sub(r"\W+", "", statement.lower())[:120]
        if key in seen:
            continue
        seen.add(key)
        questions.append({"statement": statement, "options": opts, "answer": answer,
                          "explanation": explanation, "artigo": artigo})
        if len(questions) >= limite:
            break

def generate(law_title: str, law_text: str, selection: str, quantidade: int,
             ja_tem: list | None = None) -> dict:
    """Gera em lotes paralelos de até 5 (uma chamada única de 20 demorava
    minutos e voltava curta sem avisar). Se faltar, completa com novas
    chamadas; o retorno diz quantas pediu, quantas entregou e o aviso."""
    if not (1 <= quantidade <= 20):
        raise ValueError("Quantidade inválida: escolha 5, 10 ou 20.")
    if not ai_extract.available():
        raise ValueError("A geração por IA está desligada neste servidor (sem chave Gemini/Claude). "
                         "Cadastre GEMINI_API_KEY no Render para ligar.")
    texto, labels, missing = extract_selected(law_text, selection)
    if not texto.strip():
        raise ValueError(f"Não encontrei os artigos selecionados neste texto ({', '.join(missing) or selection}).")
    if len(texto) > 90000:
        raise ValueError("Artigos demais para gerar de uma vez. Selecione menos artigos ou trechos menores.")
    questions, seen = [], set()
    for q in ja_tem or []:  # completar: não repetir o que já foi entregue
        seen.add(re.sub(r"\W+", "", str(q.get("statement") or "").lower())[:120])
    def lote(n, rodada):
        prompt = (f"Lei: {law_title}\nArtigos selecionados: {', '.join(labels)}\n"
                  f"Gere exatamente {n} questões inéditas padrão FCC somente sobre o texto abaixo. "
                  f"Rodada {rodada}: varie os pontos cobrados, sem repetir regras de outras rodadas.\n\n"
                  f"--- TEXTO DOS ARTIGOS SELECIONADOS ---\n{texto}")
        data = ai_extract.call_with_system(SYSTEM, [{"type": "text", "text": prompt}])
        return data.get("questions") or []
    erros = []
    for rodada in range(3):
        faltam = quantidade - len(questions)
        if faltam <= 0:
            break
        tamanhos = []
        while faltam > 0:
            tamanhos.append(min(5, faltam)); faltam -= tamanhos[-1]
        with ThreadPoolExecutor(max_workers=min(4, len(tamanhos))) as ex:
            futuros = [ex.submit(lote, n, rodada + 1) for n in tamanhos]
            for f in futuros:
                try:
                    _validar(f.result(timeout=200), questions, seen, quantidade)
                except Exception as exc:
                    erros.append(str(exc)[:200])
    if not questions:
        raise ValueError("A IA não devolveu questões válidas desta vez. Tente de novo."
                         + (f" ({erros[0]})" if erros else ""))
    rng = random.Random()
    for i, q in enumerate(questions):
        correta = q["options"][q["answer"]]
        erradas = [v for L, v in q["options"].items() if L != q["answer"]]
        rng.shuffle(erradas)
        alvo = "ABCDE"[i % 5]
        novas, it = {}, iter(erradas)
        for L in "ABCDE":
            novas[L] = correta if L == alvo else next(it)
        q["options"], q["answer"] = novas, alvo
    aviso = ""
    if len(questions) < quantidade:
        aviso = (f"Pedi {quantidade} e a IA entregou {len(questions)} válidas "
                 f"após completar em rodadas. Toque em Completar para gerar "
                 f"as {quantidade - len(questions)} que faltam.")
    return {"questions": questions, "labels": labels, "missing": missing,
            "provider": ai_extract.provider(), "pedidas": quantidade,
            "entregues": len(questions), "aviso": aviso}
