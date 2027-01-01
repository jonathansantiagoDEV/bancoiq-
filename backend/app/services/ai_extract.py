"""Leitura de questões por IA (Claude), usada quando o leitor automático não
consegue entender o arquivo (layout diferente, foto torta, PDF escaneado…).

Funciona com GEMINI_API_KEY (Google, tem camada gratuita) ou ANTHROPIC_API_KEY (paga).
A IA só COPIA o que está no arquivo: ela é instruída a nunca inventar gabarito.
"""
from __future__ import annotations

import base64
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from ..config import settings
from .normalize import normalize_text

API_URL = "https://api.anthropic.com/v1/messages"
CHUNK_CHARS = 9000
GEMINI_CHUNK_CHARS = 24000  # Gemini: trechos maiores = menos chamadas na fila da camada grátis
LETTERS = "ABCDE"

SYSTEM = """Você extrai questões de provas e simulados de concursos a partir de texto ou imagem.

Regras:
1. Copie SOMENTE questões (enunciado + alternativas) e o gabarito delas. Ignore capa, instruções,
   cabeçalhos, rodapés, propaganda, números de página e textos que não sejam questões.
2. Copie o enunciado e as alternativas fielmente. Pode juntar linhas quebradas e corrigir erros
   óbvios de OCR (letras trocadas), mas não reescreva nem resuma.
3. Se a questão usa um texto-base ("Leia o texto para responder às questões 3 a 5"), coloque o
   texto-base no início do enunciado de cada uma dessas questões.
4. Alternativas: use as chaves A, B, C, D, E (mesmo que no arquivo estejam como a), (A), A., etc.).
5. Questões de Certo/Errado (julgue o item): deixe "options" vazio e use answer "CERTO" ou "ERRADO".
6. answer: a letra (A–E) ou CERTO/ERRADO SOMENTE se o gabarito estiver escrito no material
   (ao lado da questão, num quadro de gabarito, num comentário). NUNCA deduza a resposta.
   Se não houver gabarito para a questão, use null. Questão anulada: null.
7. Se este trecho tiver um quadro/tabela de gabarito (ex.: "1-B 2-C", "Q001: A"), copie-o em
   "answer_key" mesmo que as questões não estejam neste trecho.
8. Se houver comentário/justificativa do gabarito, copie em "explanation" (senão "").
9. "subject": a disciplina, se o material indicar (ex.: "Direito Constitucional"); senão "".
10. Se uma questão estiver cortada no começo ou no fim do trecho (incompleta), não a inclua.

Responda APENAS com JSON válido, sem texto antes ou depois, sem ```:
{"questions":[{"number":"12","subject":"","statement":"...","options":{"A":"...","B":"..."},"answer":"B","explanation":""}],
 "answer_key":{"12":"B"}}"""


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def provider() -> str:
    """Usa o Gemini (grátis) se houver GEMINI_API_KEY; senão Claude, se houver ANTHROPIC_API_KEY."""
    if settings.gemini_api_key:
        return "gemini"
    if settings.anthropic_api_key:
        return "anthropic"
    return ""


def available() -> bool:
    return bool(provider())


def _workers() -> int:
    return 2 if provider() == "gemini" else 4  # a camada grátis do Gemini aceita poucas chamadas por minuto


def _call(content: list[dict], system: str = SYSTEM, **kw) -> dict:
    if provider() == "gemini":
        return _call_gemini(content, system, **kw)
    return _call_anthropic(content, system, **kw)


def call_with_system(system: str, content: list[dict], max_tokens: int = 16000,
                     timeout: int = 180, rapido: bool = False) -> dict:
    """Chamada genérica à IA configurada (geração de questões da lei seca).

    rapido=True usa o modelo leve e teto de saída pequeno: gerar 1 questão
    não precisa de 16k tokens nem do modelo maior — era isso que fazia
    5 questões levarem minutos."""
    return _call(content, system, max_tokens=max_tokens, timeout=timeout, rapido=rapido)


def _espera_429(corpo: str, retry_after: str) -> float | None:
    """Segundos que o Gemini pede para esperar no 429 (retryDelay do
    corpo ou header Retry-After). S-124: ignorar a dica e repetir em
    5s so queimava a cota de novo; sem dica, None (espera padrao)."""
    m = re.search(r'"retryDelay"\s*:\s*"([0-9]+(?:\.[0-9]+)?)s"', corpo or "")
    if m:
        return float(m.group(1))
    try:
        return float(retry_after)
    except (TypeError, ValueError):
        return None


def _call_gemini(content: list[dict], system: str = SYSTEM, max_tokens: int = 16000,
                 timeout: int = 180, rapido: bool = False) -> dict:
    parts = []
    for c in content:
        if c["type"] == "text":
            parts.append({"text": c["text"]})
        elif c["type"] == "image":
            parts.append({"inline_data": {"mime_type": c["source"]["media_type"], "data": c["source"]["data"]}})
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.4 if rapido else 0, "maxOutputTokens": max_tokens, "responseMimeType": "application/json",
                             # copiar questões não precisa de "raciocínio"; desligar deixa cada chamada muito mais rápida
                             "thinkingConfig": {"thinkingBudget": 0}},
    }
    modelo = settings.gemini_model_fast if rapido and settings.gemini_model_fast else settings.gemini_model
    url = GEMINI_URL.format(model=modelo)
    headers = {"x-goog-api-key": settings.gemini_api_key, "content-type": "application/json"}
    last_err = None
    # rapido (gerar questões): no máximo 3 tentativas — repetir 6x em 429
    # dormindo até 20s era o que levava a geração a 282s ao vivo.
    # S-124: a espera segue o retryDelay do Gemini (teto 35s); dica
    # maior que 90s = cota longa, falha honesta sem martelar.
    for attempt in range(3 if rapido else 6):
        try:
            r = httpx.post(url, headers=headers, json=body, timeout=timeout)
            if r.status_code in (400, 404) and modelo != settings.gemini_model:
                modelo = settings.gemini_model  # modelo rápido indisponível: usa o padrão
                url = GEMINI_URL.format(model=modelo)
                continue
            if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in body["generationConfig"]:
                body["generationConfig"].pop("thinkingConfig")  # modelo não aceita desligar o raciocínio
                continue
            if r.status_code in (429, 500, 503):
                dica = _espera_429(r.text, r.headers.get("retry-after", ""))
                last_err = (f"HTTP {r.status_code} (limite da camada grátis do Gemini"
                            + (f"; tente de novo em {int(dica)}s" if dica else "") + ")")
                if dica is not None and dica > 90:
                    raise RuntimeError(last_err)
                if rapido and attempt >= 2:
                    raise RuntimeError(last_err)
                wait = dica if dica is not None else 5 * (attempt + 1)
                time.sleep(min(35 if rapido else 60, max(1, wait)))
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"Gemini recusou a requisição (HTTP {r.status_code}): {r.text[:300]}")
            data = r.json()
            # S-070: resposta fora do schema nao derruba a importacao
            cands = data.get("candidates") if isinstance(data, dict) else None
            text = "".join(p.get("text", "") for c in (cands if isinstance(cands, list) else [])
                           if isinstance(c, dict)
                           for p in ((c.get("content") or {}).get("parts") or []
                                     if isinstance(c.get("content"), dict) else [])
                           if isinstance(p, dict))
            return _loads(text)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_err = str(exc)
            time.sleep(10)
    raise RuntimeError(f"Gemini indisponível: {last_err}")


def _call_anthropic(content: list[dict], system: str = SYSTEM, max_tokens: int = 16000,
                    timeout: int = 240, rapido: bool = False) -> dict:
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": settings.anthropic_model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": content}],
    }
    last_err = None
    for attempt in range(4):
        try:
            r = httpx.post(API_URL, headers=headers, json=body, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 529):
                last_err = f"HTTP {r.status_code}"
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            data = r.json()
            # S-070: idem no Anthropic
            blocos = data.get("content") if isinstance(data, dict) else None
            text = "".join(b.get("text", "") for b in (blocos if isinstance(blocos, list) else [])
                           if isinstance(b, dict) and b.get("type") == "text")
            return _loads(text)
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:300]
            raise RuntimeError(f"IA recusou a requisição (HTTP {exc.response.status_code}): {detail}") from exc
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_err = str(exc)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"IA indisponível: {last_err}")


def _loads(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start = text.find("{")
    if start > 0:
        text = text[start:]
    try:
        # S-335: texto da IA depois do JSON ("Espero ter ajudado")
        # derrubava o loads e perdia as questoes validas.
        parsed, _ = json.JSONDecoder().raw_decode(text)
        # S-070: JSON valido mas lista/string nao serve p/ quem chama
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass
    # resposta cortada no meio: aproveita as questões completas
    cut = text.rfind("},")
    while cut > 0:
        try:
            parsed = json.loads(text[:cut + 1] + "]}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            cut = text.rfind("},", 0, cut)
    return {"questions": [], "answer_key": {}}


def _chunks(text: str) -> list[str]:
    limit = GEMINI_CHUNK_CHARS if provider() == "gemini" else CHUNK_CHARS
    lines = normalize_text(text).split("\n")
    chunks, cur, size = [], [], 0
    q_start = re.compile(r"^\s*(?:QUEST[ÃA]O\s+\d+|\d{1,4}\s*[\.\)\-–—])", re.IGNORECASE)  # S-370
    for line in lines:
        # corta preferencialmente no início de uma questão
        if size > limit and (q_start.match(line) or size > limit * 1.4):
            chunks.append("\n".join(cur))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        chunks.append("\n".join(cur))
    return [c for c in chunks if c.strip()]


def _normaliza_certo_errado(ans: str) -> str:
    # S-777: sinonimo por extenso ("VERDADEIRO"/"FALSO"/
    # "CORRETO"/"INCORRETO", ja aceitos no texto, S-371) e
    # ponto final ("Certo.") valem CERTO/ERRADO; sem isso a
    # questao era descartada no _merge e a palavra crua nunca
    # casava no apply_key.
    return {"CERTO": "CERTO", "CERTA": "CERTO",
            "CORRETO": "CERTO", "VERDADEIRO": "CERTO",
            "ERRADO": "ERRADO", "ERRADA": "ERRADO",
            "INCORRETO": "ERRADO", "FALSO": "ERRADO",
            }.get(ans.rstrip("."), ans)


def _posicao_numerica(valor) -> int | None:
    """S-790: gabarito numerico da IA (2 ou "2" = segunda
    alternativa, como alternativa_1..5 do CSV S-531). Bool e
    fora de 1..5 nao provam posicao: sem gabarito.
    S-815: qualificado ("item 2", "opcao 3", "alternativa: 4")
    idem, como a celula do CSV (S-801); sem ele a questao
    importava sem o gabarito que a IA copiou."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor if 1 <= valor <= 5 else None
    if isinstance(valor, str):
        m = re.fullmatch(
            r"(?:(?:letra|alternativa|op[cç][aã]o|item)\s*[:\-–—]?\s*)?"
            r"([1-5])[\.:]?", valor.strip(), re.IGNORECASE)
        if m:
            return int(m.group(1))
    return None


def _merge(parts: list[dict]) -> dict:
    # S-070: trecho da IA fora do schema e ignorado, nao derruba o
    # lote inteiro nem inventa gabarito; a questao legitima fica.
    # S-205: campo nao-texto da IA vale vazio; str() entregava
    # "['...']" como texto e gabarito em lista (["B"]) casava a
    # letra dentro do repr, inventando gabarito.
    def _texto(valor):
        return valor if isinstance(valor, str) else ""

    def _opcao_texto(valor):
        # S-664: alternativa como objeto ({"text": "um"}) vale
        # pelo campo de texto; sem campo de texto, vale vazio.
        if isinstance(valor, dict):
            for campo in ("text", "texto", "option", "alternativa",
                          "opcao", "content", "conteudo"):
                if isinstance(valor.get(campo), str):
                    return valor[campo]
            return ""
        return _texto(valor)

    key: dict[str, str] = {}
    for p in parts:
        if not isinstance(p, dict):
            continue
        gabarito = p.get("answer_key")
        for n, a in (gabarito if isinstance(gabarito, dict) else {}).items():
            # S-778: chave prefixada ("Q12", "questao_12") vale
            # pelo numero dela, como ja fazia o
            # extract_answer_key; sem isso o gabarito se perdia.
            m_num = re.search(r"\d+", str(n))
            # S-790: valor numerico guarda a posicao ("2"); a
            # conversao p/ letra/CERTO-ERRADO e no uso, com as
            # alternativas da questao em vista.
            pos = _posicao_numerica(a)
            if pos is not None and m_num:
                key[m_num.group(0).lstrip("0") or "0"] = str(pos)
            elif isinstance(a, str) and a and m_num:
                key[m_num.group(0).lstrip("0") or "0"] = a
    seen, questions = set(), []
    for p in parts:
        if not isinstance(p, dict):
            continue
        questoes = p.get("questions")
        for q in (questoes if isinstance(questoes, list) else []):
            if not isinstance(q, dict):
                continue
            # S-765: enunciado em "enunciado"/"pergunta" (desvio
            # de schema em portugues, como ja valia p/ gabarito
            # S-689) vale igual; "statement" manda.
            # S-826: "question_text"/"comando" idem (ja valem
            # como coluna do CSV, S-814/S-803); a questao sumia.
            # "texto" segue fora: pode ser so o texto-base.
            # S-862: "question"/"enunciado_da_questao" idem (ja
            # valem como coluna do CSV, S-814); a questao sumia.
            stmt = re.sub(r"\s+", " ", _texto(q.get("statement"))
                          or _texto(q.get("enunciado"))
                          or _texto(q.get("pergunta"))
                          or _texto(q.get("question_text"))
                          or _texto(q.get("question"))
                          or _texto(q.get("enunciado_da_questao"))
                          or _texto(q.get("comando"))).strip()
            if len(stmt) < 10:
                continue
            num_bruto = q.get("number")
            # S-778: numero prefixado ("Q12", "Questao 12",
            # "12.") vale pelo numero dele; sem isso a questao
            # renumerava p/ a posicao e o quadro nao casava.
            m_num = re.search(
                r"\d+", str(num_bruto) if isinstance(num_bruto, int)
                and not isinstance(num_bruto, bool)
                else _texto(num_bruto))
            number = (m_num.group(0).lstrip("0")
                      if m_num and m_num.group(0).strip("0")
                      else str(len(questions) + 1))
            sig = (number, stmt.lower())  # S-270: inteiro, sem corte de 120
            if sig in seen:
                continue
            # S-765: alternativas em "alternativas"/"opcoes"
            # idem; "options" manda.
            # S-838: "choices" idem (ja vale no CSV, S-825);
            # sem ele a questao inteira era descartada.
            raw_opts = q.get("options")
            if raw_opts is None:
                raw_opts = q.get("alternativas")
            if raw_opts is None:
                raw_opts = q.get("opcoes")
            if raw_opts is None:
                raw_opts = q.get("choices")
            # S-851: "alternatives" idem (traducao direta do
            # "alternativas"); sem ele a questao era descartada.
            if raw_opts is None:
                raw_opts = q.get("alternatives")
            if isinstance(raw_opts, list):
                # S-652: lista ordenada (["um", "dois", ...]) e o
                # mesmo A..E do dict; sem isso a questao inteira
                # era descartada. Item nao-texto vale vazio.
                # S-664: lista de objetos ([{"letter": "A",
                # "text": "um"}, ...]) idem; havendo letra no
                # objeto, ela manda (lista fora de ordem nao
                # embaralha), sem letra vale a posicao.
                lista, raw_opts = raw_opts, {}
                for i, item in enumerate(lista):
                    letra = ""
                    if isinstance(item, dict):
                        bruta = item.get("letter") or item.get("letra")
                        if isinstance(bruta, str) and \
                                len(bruta.strip()) == 1 and \
                                bruta.strip().upper() in LETTERS:
                            letra = bruta.strip().upper()
                    if not letra and i < len(LETTERS):
                        letra = LETTERS[i]
                    if letra and letra not in raw_opts:
                        raw_opts[letra] = item
            if not isinstance(raw_opts, dict):
                raw_opts = {}
            else:
                # S-676: chave com o marcador ("A)", "(B)",
                # "[C]", "D.") vale pela letra dela; sem isso as
                # alternativas viravam vazias e a questao sumia.
                # Chave pelada ("A"/"a") ja presente manda.
                raw_opts = dict(raw_opts)
                for chave, valor in list(raw_opts.items()):
                    if not isinstance(chave, str):
                        continue
                    m = re.fullmatch(
                        r"\s*[\(\[\{]?([A-Ea-e])\s*[\)\]\}\.\-–—:]\s*",
                        chave)
                    # S-802: chave numerica/qualificada ("1",
                    # "alternativa_1", "opcao_b") idem a pelada,
                    # como a lista ordenada (S-652) e as colunas
                    # do CSV (S-531); sem ela a questao sumia.
                    # Fora de 1..5 nao inventa alternativa.
                    if not m:
                        m = re.fullmatch(
                            r"\s*(?:(?:alternativa|op[cç][aã]o|alt|"
                            r"option)_?)?([a-eA-E]|[1-5])\s*",
                            chave) if re.search(
                                r"alternativa|op[cç][aã]o|alt|option|"
                                r"^\s*[1-5]\s*$", chave,
                                re.IGNORECASE) else None
                    if m:
                        bruto = m.group(1)
                        letra = ("ABCDE"[int(bruto) - 1]
                                 if bruto.isdigit()
                                 else bruto.upper())
                        if letra not in raw_opts \
                                and letra.lower() not in raw_opts:
                            raw_opts[letra] = valor
            opts = {L: re.sub(r"\s+", " ", _opcao_texto(raw_opts.get(L)) or _opcao_texto(raw_opts.get(L.lower()))).strip() for L in LETTERS}
            # S-689: letra no campo "gabarito"/"resposta"/
            # "resposta_correta"/"correct_answer" (desvio do
            # schema em "answer") vale igual; "answer" manda.
            # S-701: "alternativa_correta"/"letra_correta" (ja
            # valem como coluna do CSV) e "correct_option"/
            # "correct_letter" idem; a letra se perdia.
            # S-713: "opcao_correta"/"item_correto" idem (ja
            # valem como cabeca inline, S-506); a letra se perdia.
            # S-725: "resposta_certa"/"alternativa_certa" idem
            # (ja valem como cabeca inline, S-361); idem.
            # S-790: campo numerico (answer=2) vale na mesma
            # ordem de precedencia; invalido (0/6/bool) cai p/ o
            # proximo campo, como o vazio ja caia.
            ans = ""
            for campo in ("answer", "gabarito", "resposta",
                          "resposta_correta", "correct_answer",
                          "alternativa_correta", "letra_correta",
                          "correct_option", "correct_letter",
                          "opcao_correta", "item_correto",
                          "resposta_certa", "alternativa_certa",
                          # S-850: "correct_choice"/"opcao_certa"
                          # idem; a letra se perdia.
                          "correct_choice", "opcao_certa"):
                bruto = q.get(campo)
                pos = _posicao_numerica(bruto)
                if pos is not None and not isinstance(bruto, str):
                    ans = str(pos)
                    break
                if _texto(bruto).strip():
                    ans = _texto(bruto)
                    break
            ans = (ans or key.get(number) or "").strip().upper()
            ans = _normaliza_certo_errado(ans)  # S-777
            # S-790: posicao numerica vira a letra dela; sem
            # alternativas (Certo/Errado) 1/2 valem CERTO/ERRADO
            # e 3..5 segue sem gabarito, sem descartar a questao.
            pos = _posicao_numerica(ans)
            if pos is not None:
                if sum(1 for v in opts.values() if v) < 2:
                    ans = {1: "CERTO", 2: "ERRADO"}.get(pos, "")
                else:
                    ans = LETTERS[pos - 1]
            ans = {"C": "CERTO", "E": "ERRADO"}.get(ans, ans) if sum(1 for v in opts.values() if v) < 2 else ans
            if sum(1 for v in opts.values() if v) < 2:
                if ans not in ("CERTO", "ERRADO", "CERTA", "ERRADA"):
                    if not ans:
                        opts = {"A": "Certo", "B": "Errado", "C": "", "D": "", "E": ""}
                        correct = None
                    else:
                        continue
                else:
                    opts = {"A": "Certo", "B": "Errado", "C": "", "D": "", "E": ""}
                    correct = "A" if ans.startswith("CERT") else "B"
            elif ans in ("CERTO", "ERRADO", "CERTA", "ERRADA") and \
                    opts.get("A", "").strip().lower() == "certo" and \
                    opts.get("B", "").strip().lower() == "errado":
                # S-106: C/E com A/B ja Certo/Errado — gabarito CERTO/
                # ERRADO nao e letra A-E e se perdia p/ a Curadoria.
                correct = "A" if ans.startswith("CERT") else "B"
            elif re.search(r"\b[A-E]\s*(?:OU|E|/)\s*[A-E]\b", ans):
                # S-417: gabarito duplo da IA ("B ou C") nao vira
                # so a primeira letra; ambiguo vai p/ a Curadoria
                correct = None
            else:
                m = re.search(r"\b([A-E])\b", ans)
                correct = m.group(1) if m and opts.get(m.group(1)) else None
            subject = _texto(q.get("subject")).strip() or "Não classificada"
            expl = _texto(q.get("explanation")).strip()
            seen.add(sig)
            questions.append({
                "number": int(number) if number.isdigit() else len(questions) + 1,
                "subject": subject[:120],
                "topic": subject[:160] if subject != "Não classificada" else "Não classificado",
                "statement": stmt,
                "options": opts,
                "correct": correct,
                "explanation": expl,
                "legal_basis": "",
            })
    return {
        "questions": questions,
        "found": len(questions),
        "with_answer": sum(1 for q in questions if q["correct"]),
        "with_explanation": sum(1 for q in questions if q["explanation"]),
    }


def extract_from_text(text: str) -> dict:
    chunks = _chunks(text)
    if not chunks:
        return _merge([])
    msgs = [[{"type": "text", "text": f"Trecho {i + 1} de {len(chunks)} do material:\n\n{c}"}] for i, c in enumerate(chunks)]
    with ThreadPoolExecutor(max_workers=_workers()) as pool:
        parts = list(pool.map(_call, msgs))
    return _merge(parts)


def extract_from_images(images: list[tuple[bytes, str]], per_call: int = 4) -> dict:
    groups = [images[i:i + per_call] for i in range(0, len(images), per_call)]
    msgs = []
    for g in groups:
        content = [{"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(b).decode()}}
                   for b, mt in g]
        content.append({"type": "text", "text": "Extraia as questões destas imagens (páginas em ordem)."})
        msgs.append(content)
    with ThreadPoolExecutor(max_workers=min(3, _workers())) as pool:
        parts = list(pool.map(_call, msgs))
    return _merge(parts)


def extract_answer_key(text: str) -> dict[int, str]:
    """Só o quadro de gabarito (para arquivos "_gabarito" que o leitor local não entendeu)."""
    key: dict[int, str] = {}
    for c in _chunks(text):
        part = _call([{"type": "text", "text": "Este arquivo é SÓ o gabarito de uma prova. Copie todas as respostas em "
                                               "\"answer_key\" (número -> letra ou CERTO/ERRADO) e deixe \"questions\" vazio.\n\n" + c}])
        gabarito = part.get("answer_key") if isinstance(part, dict) else None
        for n, a in (gabarito if isinstance(gabarito, dict) else {}).items():
            digits = re.sub(r"\D", "", str(n))
            # S-205: gabarito nao-texto nao vira letra pelo repr.
            # S-790: numerico (2/"2") e a posicao da alternativa.
            pos = _posicao_numerica(a)
            a = (LETTERS[pos - 1] if pos is not None
                 else a.strip().upper() if isinstance(a, str) else "")
            # S-417: duplo nao entra na chave (nem como texto cru)
            if digits and a and not re.search(
                    r"\b[A-E]\s*(?:OU|E|/)\s*[A-E]\b", a):
                # S-777: "VERDADEIRO"/"Falso." normaliza p/
                # CERTO/ERRADO, senao nunca casa no apply_key.
                key[int(digits)] = _normaliza_certo_errado(a)
    return key
