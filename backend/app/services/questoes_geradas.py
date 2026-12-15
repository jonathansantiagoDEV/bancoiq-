"""Questões inéditas geradas a partir de artigos selecionados da lei seca.

A IA (Gemini/Claude, mesma chave da leitura de arquivos) recebe SOMENTE o texto
dos artigos/trechos selecionados e cria questões padrão FCC sobre eles.
Não entram no acervo nem no progresso: é sessão de treino separada, rotulada
como inédita gerada dos artigos, nunca oficial.
"""
from __future__ import annotations

import hashlib
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import ai_extract

ART_RE = re.compile(r"^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?(?!\s*,\s*(?:[IVXLC]+\b|§|caput\b))(?:[\s.]|$)")
HEAD_RE = re.compile(r"^((T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|LIVRO|PARTE)\s+([IVXLC]+|\d+|[ÚU]NICO)\b|ATO DAS DISPOSI[ÇC][ÕO]ES)", re.I)
ROMAN = re.compile(r"^(M{0,3})(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")

SYSTEM = """Crie 1 questão inédita de concurso padrão FCC (nível médio/técnico) SOMENTE sobre o trecho de lei fornecido.
Use apenas o trecho: nunca invente artigo, inciso, prazo ou regra fora dele.
Enunciado claro (caso concreto curto ou pergunta direta), 5 alternativas A-E, uma única correta defensável pelo trecho.
Distratores plausíveis FCC: palavra trocada, exceção omitida, número/prazo alterado, troca de papéis, meio-verdade. Nada absurdo.
"explanation": no máximo 2 frases, citando artigo/inciso/parágrafo do trecho e por que a principal errada falha.
"artigo": ex. "art. 37" ou "art. 5º, XXIII". Não copie questão de prova real.
Responda APENAS JSON válido, sem ```:
{"questions":[{"statement":"...","options":{"A":"...","B":"...","C":"...","D":"...","E":"..."},"answer":"B","explanation":"...","artigo":"art. 37"}]}"""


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

# Cache por seleção: repetir a mesma seleção devolve na hora (o botão
# "Gerar novas" manda novo=True e ignora). Vive no processo; deploy limpa.
_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL = 6 * 3600


def _fatias(texto: str, labels: list[str]) -> list[str]:
    """Fatias pequenas do texto selecionado (~3,5k caracteres), uma por
    chamada: prompt curto = resposta em segundos. Antes ia o art. 5º
    inteiro (17k) + art. 37 (14k) numa chamada só de 5 questões."""
    linhas = [l for l in texto.split("\n") if l.strip()]
    fatias, cur, tam = [], [], 0
    for l in linhas:
        cur.append(l); tam += len(l) + 1
        if tam >= 3500:
            fatias.append("\n".join(cur)); cur, tam = [], 0
    if cur:
        if fatias and tam < 900:
            fatias[-1] += "\n" + "\n".join(cur)
        else:
            fatias.append("\n".join(cur))
    return fatias or [texto]


def _balancear(q: dict, i: int, rng: random.Random) -> dict:
    correta = q["options"][q["answer"]]
    erradas = [v for L, v in q["options"].items() if L != q["answer"]]
    rng.shuffle(erradas)
    alvo = "ABCDE"[i % 5]
    novas, it = {}, iter(erradas)
    for L in "ABCDE":
        novas[L] = correta if L == alvo else next(it)
    q["options"], q["answer"] = novas, alvo
    return q


def generate_stream(law_title: str, law_text: str, selection: str, quantidade: int,
                    ja_tem: list | None = None, novo: bool = False):
    """Gera 1 questão por chamada, todas em paralelo, entregando cada uma
    assim que fica pronta (streaming): a primeira aparece em segundos em
    vez de esperar o lote inteiro. Eventos: questao / fim / erro."""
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
    chave = hashlib.sha256(
        f"{law_title}|{selection.strip().lower()}|{quantidade}|"
        f"{hashlib.sha256(texto.encode()).hexdigest()}".encode()).hexdigest()
    if not novo and not ja_tem:
        hit = _CACHE.get(chave)
        if hit and time.time() - hit[0] < _CACHE_TTL:
            resultado = hit[1]
            for q in resultado["questions"]:
                yield {"tipo": "questao", "question": q}
            yield {"tipo": "fim", **{k: resultado[k] for k in
                   ("labels", "missing", "provider", "pedidas", "entregues", "aviso")},
                   "cache": True}
            return
    fatias = _fatias(texto, labels)
    rng = random.Random()
    ordem = list(range(len(fatias))); rng.shuffle(ordem)
    seen = {re.sub(r"\W+", "", str(q.get("statement") or "").lower())[:120]
            for q in ja_tem or []}
    questions: list[dict] = []
    erros: list[str] = []

    def uma(idx: int):
        fatia = fatias[ordem[idx % len(ordem)]]
        prompt = (f"Lei: {law_title} ({', '.join(labels)}). Gere exatamente 1 questão "
                  f"inédita padrão FCC somente sobre o trecho abaixo, cobrindo um ponto "
                  f"específico dele (variação {idx + 1}: escolha um ponto diferente do óbvio).\n\n"
                  f"--- TRECHO ---\n{fatia}")
        data = ai_extract.call_with_system(
            SYSTEM, [{"type": "text", "text": prompt}],
            max_tokens=1400, timeout=60, rapido=True)
        return data.get("questions") or []

    tentativas = 0
    while len(questions) < quantidade and tentativas < quantidade + 4:
        lote = min(quantidade - len(questions),
                   quantidade + 4 - tentativas)
        with ThreadPoolExecutor(max_workers=min(5, lote)) as ex:
            futuros = [ex.submit(uma, tentativas + i) for i in range(lote)]
            tentativas += lote
            for f in as_completed(futuros):
                try:
                    antes = len(questions)
                    _validar(f.result(timeout=90), questions, seen, quantidade)
                    for q in questions[antes:]:
                        yield {"tipo": "questao",
                               "question": _balancear(q, len(questions) - 1, rng)}
                except Exception as exc:
                    erros.append(str(exc)[:200])
        if erros and not questions and tentativas >= quantidade:
            break
    if not questions:
        raise ValueError("A IA não devolveu questões válidas desta vez. Tente de novo."
                         + (f" ({erros[0]})" if erros else ""))
    aviso = ""
    if len(questions) < quantidade:
        aviso = (f"Pedi {quantidade} e a IA entregou {len(questions)} válidas. "
                 f"Toque em Completar para gerar as {quantidade - len(questions)} que faltam.")
    resultado = {"questions": questions, "labels": labels, "missing": missing,
                 "provider": ai_extract.provider(), "pedidas": quantidade,
                 "entregues": len(questions), "aviso": aviso}
    if not ja_tem:
        _CACHE[chave] = (time.time(), resultado)
    yield {"tipo": "fim", **{k: resultado[k] for k in
           ("labels", "missing", "provider", "pedidas", "entregues", "aviso")},
           "cache": False}


def generate(law_title: str, law_text: str, selection: str, quantidade: int,
             ja_tem: list | None = None, novo: bool = False) -> dict:
    questions, fim = [], {}
    for evento in generate_stream(law_title, law_text, selection, quantidade,
                                  ja_tem=ja_tem, novo=novo):
        if evento["tipo"] == "questao":
            questions.append(evento["question"])
        else:
            fim = evento
    return {"questions": questions, "labels": fim.get("labels", []),
            "missing": fim.get("missing", []), "provider": fim.get("provider", ""),
            "pedidas": fim.get("pedidas", quantidade),
            "entregues": len(questions), "aviso": fim.get("aviso", ""),
            "cache": fim.get("cache", False)}
