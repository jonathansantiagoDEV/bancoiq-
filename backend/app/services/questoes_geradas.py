"""Questões inéditas geradas a partir de artigos selecionados da lei seca.

A IA (Gemini/Claude, mesma chave da leitura de arquivos) recebe SOMENTE o texto
dos artigos/trechos selecionados e cria questões no padrão da banca do edital do usuário sobre eles.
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


def _romano(n: int) -> str:
    """S-832: numero -> romano (inciso por ordinal extenso)."""
    if not 1 <= n <= 399:
        return ""
    out = ""
    for valor, simbolo in ((100, "C"), (90, "XC"), (50, "L"),
                           (40, "XL"), (10, "X"), (9, "IX"),
                           (5, "V"), (4, "IV"), (1, "I")):
        while n >= valor:
            out += simbolo
            n -= valor
    return out


def _romano_para_int(token: str) -> int:
    """S-856: romano -> numero (artigo citado em romano)."""
    valores = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100,
               "D": 500, "M": 1000}
    total = 0
    for i, c in enumerate(token):
        total += -valores[c] if i + 1 < len(token) \
            and valores[token[i + 1]] > valores[c] else valores[c]
    return total

SYSTEM = """Crie as questões inéditas pedidas, no padrão da banca do edital (nível do cargo), SOMENTE sobre o trecho de lei fornecido, cada uma sobre um ponto diferente.
Use apenas o trecho: nunca invente artigo, inciso, prazo ou regra fora dele.
Enunciado claro (caso concreto curto ou pergunta direta), 5 alternativas A-E, uma única correta defensável pelo trecho.
Distratores plausíveis de banca: palavra trocada, exceção omitida, número/prazo alterado, troca de papéis, meio-verdade. Nada absurdo.
"explanation": no máximo 2 frases, citando artigo/inciso/parágrafo DO TRECHO e por que a principal errada falha. Nunca cite a letra da alternativa na explicação (as letras são embaralhadas depois) e nunca cite artigo fora do trecho.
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
        m = re.match(r"^§\s*(\d+)[º°o]?\s*(?:-\s*([A-Z]))?", line)
        if m:
            # S-254: paragrafo com sufixo (§ 1º-A) e trecho proprio,
            # nao o mesmo id do § 1º.
            pid = str(int(m.group(1))) + (f"-{m.group(2)}" if m.group(2) else "")
            kind, id_, par_atual, inc_atual = "paragrafo", pid, pid, None
        elif re.match(r"^Par[áa]grafo [úu]nico", line, re.I):
            kind, id_, par_atual, inc_atual = "paragrafo", "unico", "único", None
        elif (m := re.match(r"^([IVXLC]+)(?:-([A-Z]))?\s*[-–—.]\s", line)) and ROMAN.match(m.group(1)):
            # S-254: inciso com sufixo (I-A) idem.
            iid = m.group(1).upper() + (f"-{m.group(2)}" if m.group(2) else "")
            kind, id_, pai, inc_atual = "inciso", iid, par_atual, iid
        elif m := re.match(r"^([a-z])\)\s", line):
            kind, id_, pai = "alinea", m.group(1), inc_atual or par_atual
        if kind:
            segs[-1]["end"] = i
            # S-345: "par" = paragrafo ancestral (inciso se repete
            # entre paragrafos; pai sozinho nao distingue a alinea).
            segs.append({"kind": kind, "id": id_, "pai": pai,
                         "par": par_atual, "start": i, "end": len(items)})
    return segs


# S-063: teto da expansao da selecao. Intervalo ja tinha teto de
# 400 por token, mas "1-400,401-800,..." repetido dentro do corpo
# de 2 MB montava dezenas de milhares de chaves (e partes, com a
# comparacao quadratica de add_parte) antes de qualquer limite —
# a rota publica do banco de ineditas prendia CPU/RAM numa
# requisicao so. 2500 artigos cobre a maior lei do catalogo com
# folga (gerar questoes ja recusa texto acima de 90 mil caracteres).
_MAX_ARTIGOS_SELECAO = 2500
_MAX_TRECHOS_SELECAO = 2500
_MAX_CARACTERES_SELECAO = 30000


def _parse_selection(selection: str) -> list[dict]:
    """Aceita "5, 37", "5-10", "5-A", "ADCT 10", "5 XXIII", "5 caput", "37 §6", "134 §§", "5 incisos"."""
    if len(selection or "") > _MAX_CARACTERES_SELECAO:
        raise ValueError("Seleção de artigos grande demais. Selecione menos artigos ou trechos menores.")
    keys: list[dict] = []
    by_id: dict[str, dict] = {}
    cur = None
    adct_pending = False
    expect = None
    last_parte = None
    total_partes = 0

    def get_key(num, suffix, adct):
        # S-409: artigo 0 nao existe; rotulava "art. 0o" em silencio
        if num < 1:
            raise ValueError(
                "Artigo invalido na selecao: escreva o numero do "
                "artigo (ex.: 5, 37, ADCT 10).")
        kid = f"{'A' if adct else 'C'}{num}{suffix}"
        if kid not in by_id:
            if len(keys) >= _MAX_ARTIGOS_SELECAO:
                raise ValueError("Artigos demais na seleção. Selecione menos artigos ou trechos menores.")
            by_id[kid] = {"num": num, "suffix": suffix, "adct": adct, "partes": None}
            keys.append(by_id[kid])
        return by_id[kid]

    def add_parte(parte):
        nonlocal last_parte, total_partes
        if cur is None:
            # S-239: qualificador sem artigo ("caput, 5") era
            # descartado e a selecao virava o artigo seguinte
            # inteiro em silencio (mesma classe S-237/S-238).
            raise ValueError(
                "Seleção incompleta: escreva o artigo antes do "
                "trecho (ex.: 5 caput, 37 § 6, 5 inciso III).")
        total_partes += 1
        if total_partes > _MAX_TRECHOS_SELECAO:
            raise ValueError("Trechos demais na seleção de artigos. Selecione menos artigos ou trechos menores.")
        if cur["partes"] is None:
            cur["partes"] = []
        if (parte["kind"] in ("alinea", "inciso") and not parte.get("pai") and last_parte
                and ((parte["kind"] == "alinea" and last_parte["kind"] in ("inciso", "paragrafo"))
                     or (parte["kind"] == "inciso" and last_parte["kind"] == "paragrafo"))):
            parte["pai"] = last_parte["id"] if last_parte["kind"] == "inciso" else (
                "único" if last_parte["id"] == "unico" else last_parte["id"])
            # S-345: o paragrafo ancestral acompanha a cadeia
            # (§ -> inciso -> alinea); sem ele a alinea casava a
            # homonima do mesmo inciso em outro paragrafo.
            if last_parte["kind"] == "paragrafo":
                parte["par"] = parte["pai"]
            elif last_parte.get("par"):
                parte["par"] = last_parte["par"]
            elif last_parte.get("pai") and (
                    str(last_parte["pai"])[0].isdigit()
                    or last_parte["pai"] in ("unico", "único")):
                parte["par"] = last_parte["pai"]
            cur["partes"] = [p for p in cur["partes"] if p is not last_parte]
        if parte not in cur["partes"]:
            cur["partes"].append(parte)
        last_parte = parte

    # Intervalo do jeito que o John digita: "2º–6º", "2 - 6", "2 a 6", "2 até 6"
    sel = re.sub(r"[–—−]", "-", selection).replace("º", "").replace("°", "")
    sel = re.sub(r"(\d+)\s+(?:a|até|ate)\s+(\d+)", r"\1-\2", sel, flags=re.I)
    sel = re.sub(r"\b([IVXLC]+)\s+(?:a|até|ate)\s+([IVXLC]+)\b", r"\1-\2", sel)
    sel = re.sub(r"(\d)\s*-\s*(\d)", r"\1-\2", sel)
    sel = re.sub(r"\b([IVXLCivxlc]+)\s*-\s*([IVXLCivxlc]+)\b", r"\1-\2", sel)
    tokens = re.sub(r"§§", " \x01 ", sel)
    tokens = re.sub(r"§\s*(?=\d)", " § ", tokens).replace("§", " § ").replace("\x01", "§§")
    tokens = re.sub(r"([,;+])", r" \1 ", tokens)
    def _incompleta():
        # S-238: qualificador sem o trecho ("5 inciso", "5 § abc")
        # nao pode alargar a selecao para o artigo inteiro em
        # silencio; erro claro vira 400/erro visivel nas rotas.
        exemplos = {"paragrafo": "o parágrafo (ex.: § 6 ou parágrafo único)",
                    "alinea": "a alínea (ex.: alínea b)",
                    "inciso": "o inciso (ex.: inciso III)"}
        raise ValueError(
            f"Seleção incompleta: complete {exemplos[expect]} "
            "ou apague a palavra para selecionar o artigo inteiro.")

    for t in tokens.split():
        low = t.lower()
        if t in ",;+" or low == "e":
            if expect:
                _incompleta()
            last_parte, expect = None, None
            continue
        if re.match(r"^art(?:igos?|s)?\.?$", low):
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
            mp = re.match(r"^(\d+)(?:-([A-Za-z]))?$", t)
            if not mp:
                _incompleta()
            expect = None
            pid = str(int(mp.group(1))) + (f"-{mp.group(2).upper()}" if mp.group(2) else "")
            add_parte({"kind": "paragrafo", "id": pid, "pai": None})
            continue
        # S-237: "alinea"/"inciso" por extenso desambiguam a letra
        # seguinte em qualquer caixa ("5 alinea B", "5 inciso i");
        # sem isso a alinea maiuscula era descartada e a selecao
        # virava o artigo inteiro.
        if low in ("alinea", "alínea"):
            expect = "alinea"; continue
        if low == "inciso":
            expect = "inciso"; continue
        if expect == "alinea":
            if not re.match(r"^[A-Za-z]$", t):
                _incompleta()
            expect = None
            add_parte({"kind": "alinea", "id": t.lower(), "pai": None})
            continue
        if expect == "inciso":
            mi = re.match(r"^([IVXLC]+)(?:-([A-Z]))?$", t.upper())
            if not mi or not ROMAN.match(mi.group(1)):
                _incompleta()
            expect = None
            iid = mi.group(1) + (f"-{mi.group(2)}" if mi.group(2) else "")
            add_parte({"kind": "inciso", "id": iid, "pai": None})
            continue
        if (m := re.match(r"^([IVXLCivxlc]+)-([IVXLCivxlc]+)$", t)) \
                and ROMAN.match(m.group(1).upper()) and ROMAN.match(m.group(2).upper()):
            if cur is None:
                raise ValueError(
                    "Seleção incompleta: escreva o artigo antes do "
                    "intervalo de incisos (ex.: 5 I-X).")
            _v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
            def _ri(s):
                n = 0
                for i, c in enumerate(s.upper()):
                    n += -_v[c] if i + 1 < len(s) and _v[s.upper()[i + 1]] > _v[c] else _v[c]
                return n
            a, b = _ri(m.group(1)), _ri(m.group(2))
            # S-239: intervalo invertido/grande ("5 X-I", "5 I-C")
            # era descartado e virava o artigo inteiro em silencio.
            if a > b:
                raise ValueError(
                    f"Intervalo de incisos invertido ({t}): escreva "
                    "do menor para o maior (ex.: I-X).")
            if b - a > 80:
                raise ValueError(
                    f"Intervalo de incisos grande demais ({t}): "
                    "selecione trechos menores.")
            if a <= b and b - a <= 80:
                _tab = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                        (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
                for n in range(a, b + 1):
                    r, x = "", n
                    for v, s in _tab:
                        while x >= v:
                            r += s; x -= v
                    add_parte({"kind": "inciso", "id": r, "pai": None})
            expect = None
            continue
        if m := re.match(r"^(\d+)-(\d+)$", t):
            a, b = int(m.group(1)), int(m.group(2))
            # S-239: intervalo invertido/grande ("10-5", "1-999")
            # sumia da selecao sem aviso (misto gerava so do resto).
            if a > b:
                raise ValueError(
                    f"Intervalo de artigos invertido ({t}): escreva "
                    "do menor para o maior (ex.: 5-10).")
            if b - a > 400:
                raise ValueError(
                    f"Intervalo de artigos grande demais ({t}): "
                    "selecione trechos menores.")
            if a <= b and b - a <= 400:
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
        # S-254: inciso com sufixo solto ("5 I-A", "92 X-A") casa o
        # trecho certo; intervalo romano-romano ja foi tratado acima.
        if cur is not None and (m := re.match(r"^([IVXLC]+)-([A-Z])$", t)) \
                and ROMAN.match(m.group(1)):
            add_parte({"kind": "inciso", "id": f"{m.group(1)}-{m.group(2)}", "pai": None})
            continue
        # S-237: maiuscula fora dos romanos I/V/X/L/C (ja tratados
        # acima como inciso) e alinea, nao descarte silencioso.
        if cur is not None and re.match(r"^[A-Za-z]$", t):
            add_parte({"kind": "alinea", "id": t.lower(), "pai": None})
            continue
        if t == ".":
            continue
        # S-254: token nao reconhecido ("5 xyz", "5 caput lixo") era
        # descartado em silencio e a selecao alargava para o artigo
        # inteiro; erro visivel, padrao S-238/S-239.
        raise ValueError(
            f"Trecho não reconhecido na seleção: {t!r}. Escreva o "
            "artigo e o trecho (ex.: 5 caput, 37 § 6, 5 inciso III, "
            "5 I-A) ou apague esse pedaço.")
    if expect:
        _incompleta()
    return keys


def _label(k: dict) -> str:
    base = f"{'ADCT ' if k['adct'] else ''}art. {k['num']}{'-' + k['suffix'] if k['suffix'] else 'º' if k['num'] <= 9 else ''}"
    if not k.get("partes"):
        return base
    nomes = []
    for p in k["partes"]:
        # S-305: pai da alinea/inciso entra no rotulo — sem ele a
        # selecao "5 § 2 alinea a" virava "art. 5, alinea a" e o
        # escopo perdia o paragrafo (citacao legitima completa
        # era rejeitada).
        # S-345: paragrafo ancestral antes do inciso-pai, senao o
        # rotulo/escopo perde o § da cadeia § -> inciso -> alinea.
        par = str(p.get("par") or "")
        if par and p["kind"] == "alinea" and str(p.get("pai") or "")[:1].isalpha() \
                and par not in ("unico", "único"):
            num, _, suf = par.partition("-")
            nome_par = f"§ {num}º" + (f"-{suf.upper()}" if suf else "")
            if nome_par not in nomes:
                nomes.append(nome_par)
        elif par in ("unico", "único") and p["kind"] == "alinea" \
                and str(p.get("pai") or "")[:1].isalpha() \
                and "parágrafo único" not in nomes:
            nomes.append("parágrafo único")
        pai = str(p.get("pai") or "")
        if pai and p["kind"] in ("alinea", "inciso"):
            if pai in ("unico", "único"):
                nome_pai = "parágrafo único"
            elif pai[0].isdigit():
                num, _, suf = pai.partition("-")
                nome_pai = f"§ {num}º" + (f"-{suf.upper()}" if suf else "")
            else:
                nome_pai = pai.upper()
            if nome_pai not in nomes:
                nomes.append(nome_pai)
        if p["kind"] == "caput":
            nomes.append("caput")
        elif p["kind"] == "inciso":
            nomes.append(p["id"])
        elif p["kind"] == "paragrafo":
            if p["id"] == "unico":
                nomes.append("parágrafo único")
            elif "-" in str(p["id"]):
                num, suf = str(p["id"]).split("-", 1)
                nomes.append(f"§ {num}º-{suf}")
            else:
                nomes.append(f"§ {p['id']}º")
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
        if not k.get("partes"):
            labels.append(_label(k))
            for b in found:
                parts.append("\n".join(b["lines"]))
            continue
        # S-240: parte pedida que nao existe no texto entrava em
        # labels como encontrada e missing vinha vazio; o rotulo
        # so traz o achado e cada parte que falta vai p/ missing.
        achadas: list[dict] = []
        blocos: list[tuple[dict, list[dict], list[int]]] = []
        for b in found:
            segs = _segmentize(b["lines"])
            chosen: list[int] = []
            for p in k["partes"]:
                for i, s in enumerate(segs):
                    # S-255: trecho com filhos leva os filhos ate o
                    # proximo irmao — paragrafo leva inciso/alinea,
                    # inciso leva alinea, plural idem. Antes o
                    # paragrafo parava no inciso e o plural entregava
                    # so a linha do pai.
                    def _com_filhos(kind_pai):
                        chosen.append(i)
                        para = ("paragrafo",) if kind_pai == "paragrafo" \
                            else ("paragrafo", "inciso")
                        j = i + 1
                        while j < len(segs) and segs[j]["kind"] not in para:
                            chosen.append(j); j += 1
                    if p["kind"] == "caput" and i == 0:
                        chosen.append(i)
                    elif p["kind"] in ("incisos", "paragrafos") and s["kind"] == p["kind"][:-1]:
                        _com_filhos(s["kind"])
                    elif s["kind"] == p["kind"] and s["id"] == p["id"] and (not p.get("pai") or s["pai"] == p["pai"]) and (not p.get("par") or s.get("par") == p["par"]):
                        if p["kind"] in ("paragrafo", "inciso"):
                            _com_filhos(p["kind"])
                        else:
                            chosen.append(i)
                    else:
                        continue
                    if p not in achadas:
                        achadas.append(p)
            blocos.append((b, segs, chosen))
        for p in k["partes"]:
            if p not in achadas:
                rotulo = _label({**k, "partes": [p]})
                if rotulo not in missing:
                    missing.append(rotulo)
        if not achadas:
            continue
        rotulo_achado = _label({**k, "partes": achadas})
        labels.append(rotulo_achado)
        for b, segs, chosen in blocos:
            linhas = [f"[{rotulo_achado}]"]
            for i in sorted(set(chosen)):
                linhas.extend(b["lines"][segs[i]["start"]:segs[i]["end"]])
            if len(linhas) > 1:
                parts.append("\n".join(linhas))
    return "\n\n".join(parts), labels, missing


def _norm(texto: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "")
                   if not unicodedata.combining(c)).lower()


# S-297: sufixo so com hifen COLADO ("103-A"); "art. 37 - a
# administracao" e travessao da frase, nao o artigo 37-A inexistente.
# S-746: separador de milhar ("art. 1.034" do CPC, "art. 1.196"
# do CC) e o mesmo numero sem o ponto; so o primeiro grupo era
# lido e a citacao virava art. 1 no escopo (fora do trecho
# passava como art. 1, legitima do 1034 era rejeitada). Ponto
# de fim de frase ("art. 37.") nao casa: milhar exige 3 digitos.
_NUM_ART = r"(\d{1,3}(?:\.\d{3})+|\d{1,4})"
# S-856: artigo em algarismo romano ("artigo XXXVII",
# "art. XXXVII", "Artigo XXX" da DUDH) tambem e citacao;
# so o numero e o ordinal extenso (S-844) eram lidos e o
# romano fora do trecho escapava do escopo. O token vem do
# norm (minusculo), mas so vale maiusculo no texto original
# e romano valido -- conferido no laco, p/ prosa apos
# "artigo" nao virar citacao.
# S-868: marcador de numero entre a palavra e o numero
# ("artigo n.º 37", "art. n. 37", "artigos n.ºs 37 e 38",
# "artigo de numero 37") tambem e a mesma citacao; so a
# forma pelada casava e a com marcador escapava do escopo.
# No norm o "º" vira "o" ("n.o"/"n.os"); marcador sem
# numero/romano depois nao casa e nao inventa citacao.
_MARCADOR_NUM = r"(?:(?:n\.?[º°o]?s?|de\s+numero|numero)\s+)?"
_ART_CIT_RE = re.compile(
    r"\barts?\.?\s*" + _MARCADOR_NUM + _NUM_ART + r"\s*(?:[º°]|o(?![a-z]))?(?:-([A-Za-z]{1,2})\b)?"
    r"|\bartigos?\s+" + _MARCADOR_NUM + _NUM_ART + r"\s*(?:[º°]|o(?![a-z]))?(?:-([A-Za-z]{1,2})\b)?"
    r"|\barts?\.?\s+" + _MARCADOR_NUM + r"([mdclxvi]{1,10})(?![a-z])\s*(?:-([a-z]{1,2})\b)?"
    r"|\bartigos?\s+" + _MARCADOR_NUM + r"([mdclxvi]{1,10})(?![a-z])\s*(?:-([a-z]{1,2})\b)?",
    re.I)


def _citacoes(texto: str) -> list[dict]:
    """Citações de artigo num texto da IA: número, sufixo (103-A), ADCT,
    parágrafo/inciso/alínea/caput quando citados junto. 'arts. 37 e 38'
    conta os dois. É a base para rejeitar artigo inventado/fora do
    trecho selecionado — a IA só pode citar o que o aluno selecionou."""
    texto = texto or ""
    # S-596: o ponto de "inc." nao encerra a frase -- a janela
    # depois do artigo corta no "." e o inciso abreviado sumia
    # dela. Troca por espaco (mesmo comprimento, indices do
    # texto original seguem valendo no norm).
    norm = re.sub(r"\b(incs?)\.(?=\s)", r"\1 ", _norm(texto))
    # S-620: idem a alinea abreviada ("art. 5, II, al. b",
    # "al. b do art. 5", "als. a e b"): o ponto cortava a
    # janela e "alinea" por extenso era a unica forma lida.
    norm = re.sub(r"\b(als?)\.(?=\s)", r"\1 ", norm)
    # S-608: idem o paragrafo abreviado ("art. 5, par. 2",
    # "par. 2 do art. 5", "pars. 1 e 2", "parag. 2", "par.
    # unico"): vira o §/§§ equivalente no mesmo comprimento,
    # e toda a leitura de paragrafo abaixo (lista, intervalo,
    # invertida) vale igual. O ponto tambem cortava a janela.
    norm = re.sub(
        r"\b(?:parags?|pars?)\.(?=\s)",
        lambda m: ("§§" if m.group(0).startswith(("pars", "parags"))
                   else "§").ljust(len(m.group(0))),
        norm)
    # S-820: paragrafo por ordinal extenso ("paragrafo
    # primeiro", "§ segundo", "paragrafos primeiro e segundo")
    # vira o numero equivalente no mesmo comprimento, e toda a
    # leitura de paragrafo abaixo (lista, invertida) vale
    # igual; so "paragrafo unico" e o numero eram lidos e o
    # extenso escapava do escopo. Ordinal de prosa vira numero
    # solto, sem palavra de paragrafo nao inventa citacao.
    _ordinais = {"primeiro": 1, "segundo": 2, "terceiro": 3,
                 "quarto": 4, "quinto": 5, "sexto": 6, "setimo": 7,
                 "oitavo": 8, "nono": 9, "decimo": 10,
                 "vigesimo": 20, "trigesimo": 30}
    norm = re.sub(
        r"\b(decimo|vigesimo|trigesimo)\s+"
        r"(primeiro|segundo|terceiro|quarto|quinto|sexto|setimo|"
        r"oitavo|nono)\b"
        r"|\b(primeiro|segundo|terceiro|quarto|quinto|sexto|"
        r"setimo|oitavo|nono|decimo|vigesimo|trigesimo)\b",
        lambda m: str(
            _ordinais[m.group(1)] + _ordinais[m.group(2)]
            if m.group(1) else _ordinais[m.group(3)]
        ).ljust(len(m.group(0))),
        norm)
    citas = []
    # S-844: artigo por ordinal extenso ("artigo quinto",
    # "artigos quinto e sexto") ja virou numero no norm
    # acima, mas a busca rodava no texto cru e a citacao
    # sumia -- artigo fora do trecho escapava do escopo.
    # Buscar no norm (mesmo comprimento; sufixo volta
    # maiusculo abaixo) vale igual p/ a forma numerica.
    for m in _ART_CIT_RE.finditer(norm):
        _romano_cit = m.group(5) or m.group(7)
        if _romano_cit:
            _grupo = 5 if m.group(5) else 7
            if not texto[m.start(_grupo):m.end(_grupo)].isupper() \
                    or not ROMAN.match(_romano_cit.upper()):
                continue
            num = _romano_para_int(_romano_cit.upper())
            suffix = (m.group(6) or m.group(8) or "").upper()
        else:
            num = int((m.group(1) or m.group(3)).replace(".", ""))
            suffix = (m.group(2) or m.group(4) or "").upper()
        # janela da citação: um pouco antes ("§ 6º do art. 37") e até o
        # fim da frase depois ("art. 37, § 6º, ...")
        # S-820: 80 antes, nao 30 -- a lista invertida por
        # extenso ("paragrafos primeiro, segundo e terceiro
        # do art. 37") e contigua e ancorada no "do", mas a
        # palavra "paragrafos" caia fora da janela de 30.
        antes = norm[max(0, m.start() - 80):m.start()]
        depois = norm[m.end():m.end() + 60].split(".")[0].split(";")[0]
        # parte citada ANTES só conta na forma "§ 6º do art. 37" /
        # "caput do art. 37"; § da frase anterior não é desta citação
        # S-297: ordinal apos o numero ("§ 6º do art.", que no _norm
        # vira "6o") e alinea antes nao casavam: a parte invertida
        # escapava da validacao de escopo.
        # S-512: plural/lista antes do artigo ("incisos I e II do
        # art. 5", "§§ 1 e 2 do...", "paragrafos 1 e 2 do...",
        # "alineas a e b do...") tambem e parte desta citacao; so
        # o singular casava e o plural escapava do escopo (S-465
        # so expandia o plural depois do artigo).
        # S-524: intervalo antes do artigo ("incisos I a III do
        # art. 5") tambem e parte da citacao; separador a/ao igual
        # ao da lista, com a ancora "do" no fim segurando a prosa.
        # S-548: virgula antes do "do" ("§ 2, inciso III, do
        # art. 5") e pontuacao da mesma citacao; sem ela a parte
        # invertida inteira escapava do escopo.
        # S-560: intervalo com hifen colado ("incisos I-III do
        # art. 5", "§§ 1-3 do...") tambem e parte da citacao.
        # S-572: intervalo com "ate" ("incisos I ate III do
        # art. 5") idem; separador ate/a/ao em toda a funcao.
        # S-645: parte invertida com virgula no lugar do "do"
        # ("§ 6o, art. 37", "inciso XXIII, art. 5o", "caput,
        # art. 37") tambem e parte desta citacao; so a forma
        # com "do" casava e a parte escapava do escopo.
        # S-796: lista de partes com barra ("incisos I/II do
        # art. 5", "§§ 1/2 do...", "alineas a/b do...") idem;
        # separador "/" em toda a leitura de lista de partes.
        # S-808: idem a lista com "ou" ("arts. 37 ou 38",
        # "incisos I ou II", "§§ 1 ou 2", "alineas a ou b");
        # separador "ou" em toda a leitura de lista.
        antes_parte = antes if re.search(
            r"(§§?\s*\d+[º°o]?(?:-[a-z0-9]{1,3})?(?:\s*(?:,|e|ou|ate|a|ao|/)\s*§?\s*\d+[º°o]?(?:-[a-z])?)*|§\s*unico"
            r"|paragrafos?\s+(?:unico|\d+[º°o]?(?:-[a-z0-9]{1,3})?)(?:\s*(?:,|e|ou|ate|a|ao|/)\s*\d+[º°o]?(?:-[a-z])?)*"
            r"|caput|(?:incisos?|incs?\.?)\s+[ivxlc]+(?:-[a-z]{1,7})?(?:\s*(?:,|e|ou|ate|a|ao|/)\s*[ivxlc]+(?:-[a-z])?)*"
            # S-832: inciso por ordinal extenso virou numero
            # no norm ("incisos primeiro e segundo" -> "incisos
            # 1 e 2"); a forma invertida numerica tambem e
            # parte desta citacao.
            r"|(?:incisos?|incs?\.?)\s+\d+(?:\s*(?:,|e|ou|ate|a|ao|/)\s*\d+)*"
            r"|(?:alineas?|als?)\s+[a-z](?:-[a-z])?(?:\s*(?:,|e|ou|ate|a|ao|/)\s*[a-z])*)(?:\s*,\s*|\s*,?\s+do\s*)$",
            antes.rstrip()) else ""
        janela = antes_parte + " " + depois
        paragrafo = None
        # S-657: ordinal antes do sufixo ("§ 6o-A", "paragrafo
        # 6o-A") tambem e sufixo; sem ele a citacao virava o
        # § 6o pelado e escapava do escopo (ou rejeitava a
        # legitima do § 6o-A selecionado).
        mp = re.search(r"§§?\s*(\d+)[º°o]?(?:-([a-z]))?|paragrafos?\s+(\d+)[º°o]?(?:-([a-z]))?", janela)
        # S-512: "§§ 1 e 2"/"paragrafos 1 e 2" e lista especifica,
        # nao "todos": so o plural sem numero vale todos.
        # S-536: singular com numero pelado ("§ 1 e 2",
        # "paragrafo 1 e 2") tambem e lista; so o primeiro era
        # conferido e o segundo escapava do escopo.
        _lista_par = re.search(
            r"(?:§§?|paragrafos?)\s+(\d+[º°o]?(?:-[a-z])?"
            r"(?:\s*(?:,|e|ou|/)\s*\d+[º°o]?(?:-[a-z])?)+)", janela)
        if ("§§" in janela or "paragrafos" in janela) \
                and not _lista_par and not mp:
            paragrafo = "todos"
        elif "paragrafo unico" in janela \
                or re.search(r"§\s*unico", janela):
            # S-608: "par. unico" virou "§ unico" no norm acima
            paragrafo = "unico"
        elif mp:
            paragrafo = str(int(mp.group(1) or mp.group(3)))
            suf = mp.group(2) or mp.group(4)
            if suf:
                paragrafo += f"-{suf.upper()}"
        inciso = None
        # S-596: abreviatura juridica ("art. 5, inc. XXIII", "inc.
        # XXIII do art. 5", "incs. I e II") e a mesma citacao;
        # so "inciso" por extenso casava e o inciso fora do
        # trecho escapava do escopo.
        mi = re.search(r"(?:inciso|inc\.?)\s+([ivxlc]{1,7})(?:-([a-z]))?\b", janela)
        if mi and ROMAN.match(mi.group(1).upper()):
            inciso = mi.group(1).upper() + (f"-{mi.group(2).upper()}" if mi.group(2) else "")
        elif re.search(r"(?:incisos?|incs?\.?)\s+\d+\b", janela):
            # S-832: "inciso primeiro"/"incisos 1 e 2" (ordinal
            # extenso ja convertido p/ numero no norm) e o
            # mesmo inciso em romano; so o romano era lido.
            _mn = re.search(r"(?:incisos?|incs?\.?)\s+(\d+)\b", janela)
            inciso = _romano(int(_mn.group(1))) or None
        else:
            # S-305: inciso depois do paragrafo ("art. 5, § 1, IX")
            # nao era lido e escapava da validacao de escopo.
            seg = texto[m.end():m.end() + 60].split(".")[0].split(";")[0]
            for mi2 in re.finditer(r",\s*([IVXLC]{1,7})(?:-([A-Z]))?\b", seg):
                if ROMAN.match(mi2.group(1)):
                    inciso = mi2.group(1) + (f"-{mi2.group(2)}" if mi2.group(2) else "")
                    break
        # S-620: "al b" (abreviatura ja sem o ponto no norm)
        # vale igual a "alinea b".
        ma = re.search(r"(?:alinea|al)\s+([a-z])\b", janela)
        alinea = ma.group(1) if ma else None
        if alinea is None:
            # S-351: alinea pelada, sem a palavra ("art. 5, § 2, b",
            # "art. 5, II, b", "art. 5, b") escapava do escopo: so
            # "alinea b" era lida e a questao citando alinea fora do
            # trecho passava. Letra solta apos paragrafo/inciso (ou
            # direto apos o artigo) e alinea; "a"/"e"/"o" de prosa
            # ("§ 1, a administracao...") nao sao: essas so contam
            # com pontuacao/fim depois da letra.
            for mb in re.finditer(
                    r"(?:^\s*|,\s*(?:§\s*(?:\d+o?(?:-[a-z])?|unico)"
                    r"|paragrafo\s+(?:\d+o?|unico)|caput"
                    r"|(?:inciso\s+)?([ivxlc]{1,7})(?:-[a-z])?)\s*)"
                    r",\s*([a-z])($|[\s,;.):])", depois):
                if mb.group(1) and not ROMAN.match(mb.group(1).upper()):
                    continue
                if mb.group(2) in "aeo" and mb.group(3).isspace() \
                        and depois[mb.end():].strip():
                    continue
                alinea = mb.group(2)
                break
        # S-322: ADCT so colado a citacao. "adct" solto na janela de
        # 60 chars depois ("art. 5, conforme o ADCT") marcava artigo
        # da CF como ADCT e rejeitava questao valida do trecho.
        adct = bool(
            re.search(r"\badct\s*,?\s*$", antes.rstrip())
            or re.match(r"\s*,?\s*(do|da|das|de)\s+(adct|ato\s+das\s+"
                        r"disposicoes\s+constitucionais\s+transitorias|"
                        r"disposicoes\s+constitucionais\s+transitorias)\b",
                        depois))
        citas.append({
            "num": num, "suffix": suffix,
            "adct": adct,
            "paragrafo": paragrafo, "inciso": inciso,
            "alinea": alinea,
            "caput": "caput" in janela,
        })
        # plural: "arts. 37 e 38" / "arts. 37, 38 e 39"
        # S-501: por extenso ("artigos 37 e 38", "artigos 5 a 7")
        # tambem expande; singular "art. 5 e 6 meses" nao.
        # S-784: lista com barra ("arts. 37/38", "art. 37/38",
        # "arts. 37, 38/39") e a mesma lista; so o primeiro era
        # conferido e o segundo escapava do escopo.
        if re.match(r"(?:arts(?=[\s.])|artigos\b)", norm[m.start():]) \
                or re.match(r"\s*/\s*(?:\d|[MDCLXVI]+(?![A-Za-z]))",
                            texto[m.end():]):
            # S-844: resto no norm -- na lista por extenso
            # ("artigos quinto e sexto") o segundo numero so
            # existe depois da conversao do ordinal.
            resto = norm[m.end():m.end() + 30]
            # S-856: idem a lista/intervalo em romano ("artigos
            # XXXVII e XXXVIII", "artigos XXXVII a XXXIX"): o
            # romano apos o separador vira numero no resto
            # (local, pode mudar de comprimento) e a expansao
            # abaixo vale igual. So maiusculo no original e
            # romano valido; palavra de prosa nao casa.
            _resto_original = texto[m.end():m.end() + 30]

            def _resto_romano(mm):
                token = mm.group(2)
                if _resto_original[mm.start(2):mm.end(2)].isupper() \
                        and ROMAN.match(token.upper()):
                    return mm.group(1) + str(
                        _romano_para_int(token.upper()))
                return mm.group(0)

            resto = re.sub(
                r"(\s*(?:,|/|\be\b|\bou\b|\ba\b|\bate\b|\bao\b|-)"
                r"\s*)([mdclxvi]{1,10})(?![a-z])",
                _resto_romano, resto)
            # S-488: intervalo "arts. 5 a 7" so conferia o 5 — o
            # 6 e o 7, fora do trecho, passavam. Expande a faixa
            # inteira (teto de 1000 artigos por citacao).
            _intervalo = re.match(
                r"\s*(?:(?i:até|ate)|a|ao|[-–—])\s*" + _NUM_ART
                + r"\s*(?:[º°]|o(?![a-z]))?(?:-([A-Za-z]{1,2})\b)?", resto)
            if _intervalo and int(
                    _intervalo.group(1).replace(".", "")) != num:
                _fim = int(_intervalo.group(1).replace(".", ""))
                _passo = 1 if _fim > num else -1
                _nums = list(range(num + _passo, _fim, _passo))[:999]
                for _n in _nums + [_fim]:
                    citas.append({
                        "num": _n,
                        "suffix": ((_intervalo.group(2) or "").upper()
                                   if _n == _fim else ""),
                        "adct": adct, "paragrafo": None,
                        "inciso": None, "alinea": None,
                        "caput": False})
            for extra in re.finditer(r"(?:,|\be\b|\bou\b|/)\s*" + _NUM_ART + r"\s*(?:[º°]|o(?![a-z]))?(?:-([A-Za-z]{1,2})\b)?", resto):
                citas.append({"num": int(extra.group(1).replace(".", "")),
                              "suffix": (extra.group(2) or "").upper(),
                              "adct": citas[-1]["adct"], "paragrafo": None,
                              "inciso": None, "alinea": None, "caput": False})
                if not re.match(r"\s*(?:,|/|\be\b|\bou\b)",
                                resto[extra.end():]):
                    break
        # S-465: parte citada em plural/lista ("incisos I e II",
        # "alineas a e b", "I e II", "§ 1 e § 2") so conferia a
        # primeira — ou nenhuma, no plural com palavra. Cada parte
        # alem da principal vira citacao propria do mesmo artigo,
        # para o escopo conferir todas.
        def _extra(**parte):
            citas.append({"num": num, "suffix": suffix, "adct": adct,
                          "paragrafo": None, "inciso": None,
                          "alinea": None, "caput": False, **parte})
        # S-524: intervalo de partes ("incisos I a III", "§§ 1 a 3",
        # "alineas a a c") cita todos os trechos da faixa, nao so
        # as pontas -- cada um vira citacao propria p/ o escopo
        # conferir, igual a lista do S-465. Invertido idem.
        # S-560: hifen colado ("incisos I-III", "§§ 1-3",
        # "alineas a-c") e o mesmo intervalo; espacado e
        # pontuacao de prosa e sufixo (I-A, § 1-A) nao e faixa.
        _m_par_int = re.search(
            r"(?:§§?|paragrafos?)\s*(\d+)[º°o]?"
            r"(?:\s+(?:ate|a|ao)\s+§?\s*|[-–—]§?)(\d+)",
            janela)
        if _m_par_int:
            _a, _b = int(_m_par_int.group(1)), int(_m_par_int.group(2))
            _passo = 1 if _b >= _a else -1
            for _n in list(range(_a, _b + _passo, _passo))[:100]:
                if str(_n) != paragrafo:
                    _extra(paragrafo=str(_n))
        _m_inc_int = re.search(
            r"(?:(?:incisos?|incs?\.?)\s+|,\s*)([ivxlc]+)"
            r"(?:\s+(?:ate|a|ao)\s+|[-–—])([ivxlc]+)\b",
            janela)
        if _m_inc_int and ROMAN.match(_m_inc_int.group(1).upper()) \
                and ROMAN.match(_m_inc_int.group(2).upper()):
            _v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
            def _ri(s):
                n = 0
                for i, c in enumerate(s):
                    n += -_v[c] if i + 1 < len(s) and _v[s[i + 1]] > _v[c] else _v[c]
                return n
            _a, _b = _ri(_m_inc_int.group(1).upper()), _ri(_m_inc_int.group(2).upper())
            _passo = 1 if _b >= _a else -1
            _tab = [(100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
            for _n in list(range(_a, _b + _passo, _passo))[:80]:
                _r, _x = "", _n
                for _val, _s in _tab:
                    while _x >= _val:
                        _r += _s
                        _x -= _val
                if _r != inciso:
                    _extra(inciso=_r)
        _m_al_int = re.search(
            r"(?:alineas?|als?)\s+([a-z])(?:\s+(?:ate|a|ao)\s+|[-–—])([a-z])(?![a-z])",
            janela)
        if _m_al_int:
            _a, _b = ord(_m_al_int.group(1)), ord(_m_al_int.group(2))
            _passo = 1 if _b >= _a else -1
            for _n in range(_a, _b + _passo, _passo):
                if chr(_n) != alinea:
                    _extra(alinea=chr(_n))
        if paragrafo and paragrafo != "todos":
            _vistos = {paragrafo}
            for mp2 in re.finditer(
                    r"§\s*(\d+)[º°o]?(?:-([a-z]))?|paragrafo\s+(\d+)[º°o]?(?:-([a-z]))?",
                    janela):
                _suf = mp2.group(2) or mp2.group(4)
                _pid = str(int(mp2.group(1) or mp2.group(3))) \
                    + (f"-{_suf.upper()}" if _suf else "")
                if _pid not in _vistos:
                    _vistos.add(_pid)
                    _extra(paragrafo=_pid)
            # S-512: numeros pelados da lista plural ("§§ 1 e 2",
            # "paragrafos 1 e 2") nao tem §/palavra propria.
            # S-536: idem na lista singular; numero final seguido
            # de unidade ("§ 1 e 2 meses") e prosa, nao paragrafo.
            if _lista_par:
                _nums_lista = list(re.finditer(
                    r"(\d+)[º°o]?(?:-([a-z]))?", _lista_par.group(1)))
                if len(_nums_lista) > 1 and re.match(
                        r"\s*(?:meses|mes|anos|ano|dias|dia|horas|hora|"
                        r"minutos|segundos|reais|salarios|vezes|incisos|"
                        r"alineas|artigos)\b",
                        janela[_lista_par.end():]):
                    _nums_lista = _nums_lista[:-1]
                for mp3 in _nums_lista:
                    _pid = str(int(mp3.group(1))) \
                        + (f"-{mp3.group(2).upper()}" if mp3.group(2) else "")
                    if _pid not in _vistos:
                        _vistos.add(_pid)
                        _extra(paragrafo=_pid)
        _incisos: list[str] = []
        _mi_plural = re.search(
            r"(?:incisos?|incs?\.?)\s+([ivxlc]{1,7}(?:-[a-z])?"
            r"(?:\s*(?:,|e|ou|/)\s*[ivxlc]{1,7}(?:-[a-z])?)+)", janela)
        if _mi_plural:
            _incisos = [t.upper() for t in re.findall(
                r"[ivxlc]{1,7}(?:-[a-z])?", _mi_plural.group(1))]
        elif re.search(r"(?:incisos?|incs?\.?)\s+\d+\s+(?:ate|a|ao)\s+\d+",
                       janela):
            # S-832: intervalo numerico ("incisos primeiro a
            # terceiro") cita a faixa inteira, igual ao romano.
            _mi2 = re.search(
                r"(?:incisos?|incs?\.?)\s+(\d+)\s+(?:ate|a|ao)\s+(\d+)",
                janela)
            _a2, _b2 = int(_mi2.group(1)), int(_mi2.group(2))
            _passo2 = 1 if _b2 >= _a2 else -1
            _incisos = [r for r in (_romano(n) for n in list(
                range(_a2, _b2 + _passo2, _passo2))[:80]) if r]
        elif re.search(r"(?:incisos?|incs?\.?)\s+\d+\s*(?:,|e|ou|/)\s*\d+",
                       janela):
            # S-832: lista numerica do ordinal extenso
            # ("incisos primeiro, segundo e terceiro"); cada
            # um vira citacao propria, igual a lista romana.
            _ml = re.search(
                r"(?:incisos?|incs?\.?)\s+(\d+(?:\s*(?:,|e|ou|/)\s*\d+)+)",
                janela)
            _incisos = [r for r in (_romano(int(n)) for n in
                                    re.findall(r"\d+", _ml.group(1)))
                        if r]
        elif inciso:
            _seg = texto[m.end():m.end() + 60].split(".")[0].split(";")[0]
            _mi_lista = re.search(
                r",\s*([IVXLC]{1,7}(?:-[A-Z])?"
                r"(?:\s*(?:,|e|ou|/)\s*[IVXLC]{1,7}(?:-[A-Z])?)+)\b", _seg)
            if _mi_lista:
                _incisos = re.findall(r"[IVXLC]{1,7}(?:-[A-Z])?",
                                      _mi_lista.group(1))
        for _iid in _incisos:
            if _iid != inciso and ROMAN.match(_iid.split("-")[0]):
                _extra(inciso=_iid)
        _ma_plural = re.search(
            r"(?:alineas?|als?)\s+([a-z])((?:\s*(?:,|e|ou|/)\s*[a-z](?![a-z]))+)",
            janela)
        if _ma_plural:
            _letras = [_ma_plural.group(1)]
            for _mc in re.finditer(r"(?:,|e|ou|/)\s*([a-z])(?![a-z])",
                                   _ma_plural.group(2)):
                _letra = _mc.group(1)
                _depois_letra = janela[_ma_plural.start(2) + _mc.end():]
                # "alineas a e o paragrafo": a/e/o de prosa nao e
                # alinea (mesma guarda do S-351)
                if _letra in "aeo" and _depois_letra[:1].isspace() \
                        and _depois_letra.strip():
                    continue
                _letras.append(_letra)
            for _letra in _letras:
                if _letra != alinea:
                    _extra(alinea=_letra)
        elif alinea:
            # alinea pelada em lista ("art. 5, II, a e b"): a
            # segunda escapava; a/e/o como segunda e prosa, fora.
            _mb_lista = re.search(
                rf",\s*{alinea}\s*(?:e|ou|/)\s*([b-df-np-z])(?![a-z])", depois)
            if _mb_lista:
                _extra(alinea=_mb_lista.group(1))
    return citas


def _selecionados(texto: str, labels: list[str] | None) -> dict:
    """Artigos (e partes) que estão DE FATO no trecho selecionado.
    Rótulo sem parte = artigo inteiro; rótulo com parte (caput, §,
    inciso...) restringe àquela parte, mesmo que a linha 'Art. N'
    apareça no trecho parcial. Artigo presente como cabeçalho no
    trecho e sem rótulo restritivo conta inteiro."""
    sel: dict[tuple[int, str], dict] = {}

    def entrada(num, suffix):
        return sel.setdefault((num, suffix), {"adct": set(), "partes": set()})

    for label in labels or []:
        for cit in _citacoes(label):
            e = entrada(cit["num"], cit["suffix"])
            e["adct"].add(bool(cit["adct"]))
            norm = _norm(label)
            partes = set()
            if cit["caput"] or "caput" in norm:
                partes.add(("caput", None))
            if "incisos" in norm:
                partes.add(("incisos", None))
            if "paragrafos" in norm:
                partes.add(("paragrafos", None))
            if cit["paragrafo"]:
                partes.add(("paragrafo", cit["paragrafo"]))
            if cit["inciso"]:
                partes.add(("inciso", cit["inciso"]))
            if cit["alinea"]:
                partes.add(("alinea", cit["alinea"]))
            # S-298: rotulo com varias partes ("art. 5º, I, II",
            # "art. 37, § 1º, § 2º") so reconhecia a primeira via
            # _citacoes e rejeitava questao valida da 2a parte em
            # diante. Varrer o rotulo inteiro.
            for mp in re.finditer(r"§\s*(\d+)[º°o]?(?:-([a-z]))?", norm):
                pid = str(int(mp.group(1)))
                if mp.group(2):
                    pid += f"-{mp.group(2).upper()}"
                partes.add(("paragrafo", pid))
            if "paragrafo unico" in norm:
                partes.add(("paragrafo", "unico"))
            for mi in re.finditer(r",\s*([IVXLC]{1,7})(?:-([A-Z]))?\b", label):
                if ROMAN.match(mi.group(1)):
                    iid = mi.group(1) + (f"-{mi.group(2)}" if mi.group(2) else "")
                    partes.add(("inciso", iid))
            for ma in re.finditer(r"alinea\s+([a-z])\b", norm):
                partes.add(("alinea", ma.group(1)))
            if partes:
                if e["partes"] is not None:  # inteiro já selecionado vence
                    e["partes"].update(partes)
            else:
                e["partes"] = None  # artigo inteiro selecionado
    # S-305: partes exatas presentes no trecho (filhos do
    # paragrafo/inciso selecionado, S-255): sem isto, tirar o
    # escape generico rejeitaria alinea legitima do paragrafo
    # certo. Blocos do trecho comecam com "[rotulo]".
    for m in re.finditer(r"^\[([^\]]+)\]\n(.*?)(?=^\[|\Z)",
                         texto or "", re.M | re.S):
        for cit in _citacoes(m.group(1)):
            e = sel.get((cit["num"], cit["suffix"]))
            if e is None or e["partes"] is None:
                continue
            for linha in m.group(2).splitlines():
                mi = re.match(r"^([IVXLC]+)(?:-([A-Z]))?\s*[-–—.]\s", linha)
                if mi and ROMAN.match(mi.group(1)):
                    iid = mi.group(1) + (f"-{mi.group(2)}" if mi.group(2) else "")
                    e["partes"].add(("inciso", iid))
                for ma in re.finditer(r"(?:^|[;:]\s)([a-z])\)\s", linha):
                    e["partes"].add(("alinea", ma.group(1)))
    for bloco in split_articles(texto or ""):
        e = entrada(bloco["num"], bloco["suffix"])
        e["adct"].add(bool(bloco["adct"]))
        if (bloco["num"], bloco["suffix"]) not in {
                (c["num"], c["suffix"]) for label in labels or []
                for c in _citacoes(label)}:
            e["partes"] = None
    return sel


def _citacao_no_trecho(cit: dict, sel: dict) -> bool:
    e = sel.get((cit["num"], cit["suffix"]))
    if e is None:
        return False
    if cit["adct"] and True not in e["adct"]:
        return False
    partes = e["partes"]
    if partes is None:
        return True
    if cit["caput"] and ("caput", None) not in partes:
        return False
    if cit["paragrafo"]:
        if cit["paragrafo"] == "todos":
            if ("paragrafos", None) not in partes and not any(
                    k == "paragrafo" for k, _ in partes):
                return False
        elif (("paragrafo", cit["paragrafo"]) not in partes
              and ("paragrafos", None) not in partes):
            return False
    # S-305: sem escape generico — inciso/alinea citados so
    # passam se existem de fato no trecho (partes exatas
    # coletadas em _selecionados) ou se o plural foi selecionado.
    # Antes qualquer paragrafo selecionado liberava alinea de
    # outro paragrafo e inciso inexistente.
    if cit["inciso"] and not (
            ("inciso", cit["inciso"]) in partes
            or ("incisos", None) in partes):
        return False
    if cit["alinea"] and ("alinea", cit["alinea"]) not in partes:
        return False
    return True


# S-584: "a alternativa correta e a B", "Correta: B" e "B esta
# correta" tambem citam a letra (que o balanceamento troca).
# S-632: idem as formas com errada/certa ("A esta errada",
# "Alternativa certa: B", "A certa e a B", "B e a certa",
# "Erradas: A e C"); letra maiuscula exigida p/ "A lei esta
# errada"/"A certa e a igualdade..." seguirem prosa.
# S-681: idem as formas com palavra interposta/parenteses que o
# banco do Spider ja tratava (S-635/S-648/S-660): "B, portanto,
# e a correta", "B e a alternativa/unica correta", "(B) esta
# correta", "B e a resposta"/"B e o gabarito".
# S-694: idem falsa/verdadeira e rotulo singular com dois-pontos
# do S-685: "B e falsa", "A e C sao falsas", "Falsas: A e C",
# "Errada: A", "Certa: B", "Alternativa: B", "Letra: B".
# S-706: idem parenteses com falsa/verdadeira e rotulo sem
# dois-pontos do S-697: "(B) e falsa", "B) e a verdadeira",
# "Errada e A", "Erradas sao A e C".
# S-718: idem parenteses com resposta/gabarito, palavra
# interposta com falsa/verdadeira e rotulo invertido do S-709:
# "(B) e a resposta", "B) e o gabarito", "A, portanto, e falsa",
# "Verdadeira e B", "Certo e B".
_LETRA_EXPLICACAO_RE = re.compile(
    r"\b(?i:alternativa|letra|op[cç][aã]o|item)\s+([A-E])\b"
    r"|\b(?i:gabarito)\s*[:=]?\s*(?:(?i:é|eh)\s+)?(?:(?i:a|letra|alternativa)\s+)?([A-E])\b"
    r"|\b(?i:resposta)(?:\s+(?i:correta))?\s+(?:(?i:é|eh)\s+)?(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?i:alternativa)\s+(?i:correta)\s+(?i:é|eh)\s+(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?i:correta)\s*[:=]\s*(?:(?i:a)\s+)?([A-E])\b"
    r"|\b([A-E])\s+(?i:está|esta)\s+(?i:correta)\b"
    r"|\b(?i:alternativa|letra|op[cç][aã]o|item|resposta|gabarito)"
    r"\s+(?i:certa|certo)\s*(?:[:=]|(?i:é|eh))?\s*"
    r"(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?:(?i:a)\s+)?(?i:certa|correta)\s+(?i:é|eh)\s+"
    r"(?:(?i:a)\s+)?([A-E])\b"
    r"|\b([A-E])\s+(?i:é|eh)\s+(?:(?i:a)\s+)?"
    r"(?i:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|\b([A-E])(?:\s*,\s*[A-E])*(?:\s+(?i:e)\s+[A-E])?\s+"
    r"(?i:está|esta|estão|estao|é|eh|são|sao)\s+(?:(?i:a)\s+)?"
    r"(?i:errada|erradas|incorreta|incorretas|falsa|falsas|"
    r"verdadeira|verdadeiras|correta|corretas|certa|certas)\b"
    r"|\b(?i:erradas|incorretas|falsas|errada|incorreta|falsa|"
    r"certa|alternativa|letra|op[cç][aã]o|item)\s*[:=]\s*"
    r"(?:(?i:a)\s+)?([A-E])\b"
    r"|\b([A-E])\s*,\s*(?i:portanto|logo|assim)\s*,\s*(?i:é|eh)\s+"
    r"(?:(?i:a)\s+)?(?i:correta|certa|falsa|verdadeira|errada|incorreta)\b"
    r"|\b([A-E])\s+(?i:é|eh)\s+(?:(?i:a)\s+)?"
    r"(?:(?:(?i:alternativa|op[cç][aã]o|letra)\s+)"
    r"|(?i:única|unica)\s+"
    r"(?:(?:(?i:alternativa|op[cç][aã]o|letra)\s+)?))"
    r"(?i:correta|certa)\b"
    r"|\(?([A-E])\)\s+(?i:está|esta|é|eh)\s+(?:(?i:a)\s+)?"
    r"(?i:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|\b([A-E])\s+(?i:é|eh)\s+"
    r"(?:(?i:a)\s+(?i:resposta)|(?i:o)\s+(?i:gabarito))\b"
    r"|\b(?i:errada|incorreta|falsa)\s+(?i:é|eh)\s+"
    r"(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?i:erradas|incorretas|falsas)\s+(?i:são|sao)\s+([A-E])\b"
    r"|\(?([A-E])\)\s+(?i:é|eh)\s+"
    r"(?:(?i:a)\s+(?i:resposta)|(?i:o)\s+(?i:gabarito))\b"
    r"|\b(?i:verdadeira|certo)\s+(?i:é|eh)\s+"
    r"(?:(?i:a)\s+)?([A-E])\b"
    # S-730: rotulo com qualificador ("Gabarito oficial: B",
    # "Resposta definitiva: B", "Resposta final e B"), forma
    # do S-721 no banco do Spider, tambem cita a letra.
    r"|\b(?i:gabarito|resposta)\s+"
    r"(?i:oficial|definitivo|definitiva|final)\s*"
    r"(?:[:=]|(?i:é|eh))?\s*"
    r"(?:(?i:a|letra|alternativa)\s+)?([A-E])\b"
    # S-760: posicao ordinal tambem cita a alternativa ("a
    # quarta alternativa reproduz o caput", "a ultima opcao",
    # "4a alternativa"), forma do S-749 no banco do Spider: o
    # embaralhamento muda quem esta naquela posicao igual muda
    # a letra. Ordinal de outra coisa ("quarta hipotese do
    # artigo") nao casa: exige o substantivo da alternativa.
    r"|\b(?i:primeir[oa]s?|segund[oa]s?|terceir[oa]s?|quart[oa]s?|"
    r"quint[oa]s?|últim[oa]s?|ultim[oa]s?|penúltim[oa]s?|"
    r"penultim[oa]s?|[1-5][ªº])\s+"
    r"(?i:alternativas?|opção|opções|opcao|opcoes|item|itens|"
    r"assertivas?|afirmativas?)\b"
    # S-770: posicao numerica ("alternativa 4", "alternativa
    # nº 4", "opcao de numero 4", "item nº 4") tambem cita a
    # posicao; so a ordinal do S-760 era detectada.
    r"|\b(?i:alternativas?|opção|opções|opcao|opcoes)\s+"
    r"(?:(?i:de)\s+)?(?:(?i:n[º°o]\.?|número|numero|#)\s*)?"
    r"[1-5][ªº]?(?![0-9])"
    r"|\b(?i:item|itens|assertivas?|afirmativas?)\s+"
    r"(?:(?i:de)\s+)?(?i:n[º°o]\.?|número|numero|#)\s*"
    r"[1-5][ªº]?(?![0-9])"
    # S-797: letra entre parenteses/colchetes/aspas apos o
    # rotulo ("a alternativa (D) reproduz", "gabarito: (D)",
    # "a alternativa 'D'") tambem cita a letra; so a pelada
    # casava. Fecha com a pontuacao p/ prosa ("alternativa
    # (correta)", "item (I)") seguir valendo.
    r"|\b(?i:alternativa|letra|op[cç][aã]o|item|resposta|"
    r"gabarito|correta|certa|errada|incorreta|falsa)"
    r"(?:\s+(?i:correta|certa|certo|oficial|definitiva|final))?"
    r"\s*(?:[:=]|(?i:é|eh|e(?=\s)))?\s*"
    r"(?:(?i:a|letra|alternativa)\s+)?"
    r"[\"'“‘(\[]\s*([A-E])\s*[\"'”’)\]]"
    # S-809: letra sem verbo ("(D) correta", "D correta",
    # "D, a correta,", "D: correta"), forma do banco do
    # Spider, tambem cita a letra; "A correta..." (artigo)
    # fora da forma pelada p/ prosa seguir valendo.
    r"|\(([A-E])\)\s+"
    r"(?i:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|\b([B-E])\s+"
    r"(?i:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|\b([A-E])\s*[:\-–—]\s*"
    r"(?i:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|\b([A-E])\s*,\s*(?i:a)\s+(?i:correta|certa)\s*,"
    # S-821: verbo de marcar com a letra ("Assinale a D",
    # "Marque a D", "a ser assinalada e a D"), forma do banco
    # do Spider, tambem cita a letra; "Assinale a alternativa
    # correta..." segue prosa.
    r"|\b(?i:assinal\w+|marc\w+|marq\w+|escolh\w+|opt\w+|"
    r"selecion\w+|indic\w+)\s+(?:(?i:é|eh|e(?=\s))\s+)?"
    r"(?:(?i:a|o|pela|pelo)\s+)?([A-E])\b"
    # S-833: letra como escolhida ("D e a escolhida", "A
    # escolha recai sobre a D", "Fico com a D", "Vou de D"),
    # forma do banco do Spider, tambem cita a letra; "Fico
    # com a igualdade..." segue prosa.
    r"|\b([A-E])\s+(?i:é|eh|e(?=\s))\s+(?:(?i:a)\s+)?"
    r"(?i:escolhida|escolhido)\b"
    r"|\b(?i:escolha|gabarito|resposta)\s+(?i:recai)\s+"
    r"(?:(?i:sobre|na|no)\s+)?(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?i:fico)\s+(?i:com)\s+(?:(?i:a)\s+)?([A-E])\b"
    r"|\b(?i:vou)\s+(?i:de|com)\s+(?:(?i:a)\s+)?([A-E])\b")


def _explicacao_coerente(explanation: str, opts: dict, answer: str) -> bool:
    """Gabarito x explicação: rejeita explicação que cita letra de
    alternativa (o balanceamento embaralha as letras e a explicação
    passaria a apontar para outra), que afirma o texto de um distrator
    como resposta, ou que diz que o texto da correta está errado.
    Citar o distrator para refutar ('não é X, pois...') continua válido."""
    if _LETRA_EXPLICACAO_RE.search(explanation or ""):
        return False
    correta = _norm(opts.get(answer, "")).strip(" .")
    distratores = [_norm(v).strip(" .") for L, v in opts.items() if L != answer]
    for frase in re.split(r"[.;]", _norm(explanation)):
        negada = bool(re.search(r"\b(nao|nunca|errad|incorret|fals|vedado|proibido)", frase))
        afirma = bool(re.search(r"\b(correta|resposta|gabarito|deve ser|e a|e o)\b", frase))
        if correta and len(correta) >= 25 and correta in frase and negada:
            return False
        if afirma and not negada:
            for d in distratores:
                if len(d) >= 25 and d in frase:
                    return False
    return True


def _validar(raw, questions, seen, limite, trecho: str = "",
             labels: list[str] | None = None):
    """Aceita só questão ancorada no trecho selecionado: o artigo do
    campo 'artigo', toda citação da explicação e do enunciado têm de
    estar no trecho (artigo fora da seleção = rejeitada, nunca
    'corrigida' inventando gabarito), a explicação tem de citar o mesmo
    artigo e ser coerente com o gabarito. Sem trecho informado (chamada
    antiga), mantém só as validações estruturais."""
    sel = _selecionados(trecho, labels) if (trecho or labels) else None
    # S-071: questao da IA fora do schema e ignorada, nao perde o lote
    for q in (raw if isinstance(raw, list) else []):
        if not isinstance(q, dict):
            continue
        # S-204: campo nao-texto (lista/dict da IA) vale vazio e a
        # questao e rejeitada; str() entregava "['...']" como texto.
        def _texto(valor):
            return valor.strip() if isinstance(valor, str) else ""
        statement = _texto(q.get("statement"))
        options = q.get("options")
        if not isinstance(options, dict):
            options = {}
        answer = _texto(q.get("answer")).upper()
        explanation = _texto(q.get("explanation"))
        artigo = _texto(q.get("artigo"))
        opts = {L: _texto(options.get(L)) for L in "ABCDE"}
        if not statement or answer not in tuple("ABCDE") or not explanation or not artigo:
            continue
        if any(not v for v in opts.values()) or len({_norm(v) for v in opts.values()}) < 5:
            continue
        if not _explicacao_coerente(explanation, opts, answer):
            continue
        if sel is not None:
            citas_artigo = _citacoes(artigo)
            citas_explicacao = _citacoes(explanation)
            if not citas_artigo or not citas_explicacao:
                continue
            # S-425: alternativa tambem cita — distrator citando
            # artigo fora do trecho escapava da validacao de escopo.
            if not all(_citacao_no_trecho(c, sel)
                       for c in citas_artigo + citas_explicacao
                       + _citacoes(statement)
                       + [c for v in opts.values()
                          for c in _citacoes(v)]):
                continue
            # explicação ancorada no mesmo artigo do campo 'artigo'
            if not ({(c["num"], c["suffix"]) for c in citas_artigo}
                    & {(c["num"], c["suffix"]) for c in citas_explicacao}):
                continue
        key = re.sub(r"\W+", "", statement.lower())  # S-270: inteiro, sem corte de 120
        if key in seen:
            continue
        seen.add(key)
        questions.append({"statement": statement, "options": opts, "answer": answer,
                          "explanation": explanation, "artigo": artigo})
        if len(questions) >= limite:
            break


SYSTEM_CONFERENCIA = """Você é o revisor de uma prova. Responda cada questão usando SOMENTE o trecho de lei fornecido.
Se houver mais de uma alternativa correta, nenhuma correta, ou o trecho não bastar para decidir, responda "X".
Responda APENAS JSON válido, sem ```, na ordem das questões:
{"respostas":["A","X"]}"""


def _conferir(trecho: str, candidatas: list[dict]) -> list[dict]:
    """Conferência cega (Claude, fiscalização 2026-12-21): segunda chamada
    resolve as questões SEM ver o gabarito; só passa a questão em que o
    revisor chega à mesma letra. Complementa a validação determinística
    de artigo/explicação — não a substitui. Falha da chamada propaga:
    questão não conferida não é entregue."""
    if not candidatas:
        return []
    enunciados = "\n\n".join(
        f"Questão {n}: {q['statement']}\n" + "\n".join(f"{L}) {q['options'][L]}" for L in "ABCDE")
        for n, q in enumerate(candidatas, start=1))
    data = ai_extract.call_with_system(
        SYSTEM_CONFERENCIA,
        [{"type": "text", "text": f"--- TRECHO ---\n{trecho}\n\n--- QUESTÕES ---\n{enunciados}"}],
        max_tokens=300 + 20 * len(candidatas), timeout=60, rapido=True)
    respostas = data.get("respostas") if isinstance(data, dict) else None
    # S-072: string/dict zipava caractere/chave e alinhava falso
    if not isinstance(respostas, list) or len(respostas) != len(candidatas):
        return []  # resposta desalinhada: não dá para saber qual é de qual
    return [q for q, r in zip(candidatas, respostas)
            if str(r or "").strip().upper() == q["answer"]]


# Cache por seleção: repetir a mesma seleção devolve na hora (o botão
# "Gerar novas" manda novo=True e ignora). Vive no processo; deploy limpa.
# S-036: teto de entradas — o TTL so era conferido ao reler a mesma
# chave, entao selecao que nunca volta ficava na memoria para sempre.
_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL = 6 * 3600
_CACHE_MAX = 64
# Cache persistente tambem tem teto: linha sem uso ha muito tempo sai e
# o total nao passa de _CACHE_DB_MAX (sai a de uso mais antigo). E
# resultado regeneravel, nunca dado de conta/acervo/progresso.
_CACHE_DB_MAX = 2000
_CACHE_DB_TTL_DIAS = 90


def _cache_mem_put(chave: str, resultado: dict):
    agora = time.time()
    for outra, (quando, _dados) in list(_CACHE.items()):
        if agora - quando >= _CACHE_TTL:
            del _CACHE[outra]
    _CACHE.pop(chave, None)
    while len(_CACHE) >= _CACHE_MAX:
        del _CACHE[min(_CACHE, key=lambda c: _CACHE[c][0])]
    _CACHE[chave] = (agora, resultado)


def _cache_db_get(chave: str):
    try:
        import json as _json
        from datetime import datetime
        from ..database import SessionLocal
        from ..models import QuestoesGeradasCache
        db = SessionLocal()
        try:
            row = db.get(QuestoesGeradasCache, chave)
            if row and row.dados:
                row.ultimo_uso = datetime.utcnow(); db.commit()
                return _json.loads(row.dados)
        finally:
            db.close()
    except Exception:
        return None
    return None


def _cache_db_put(chave: str, resultado: dict):
    try:
        import json as _json
        from datetime import datetime, timedelta
        from ..database import SessionLocal
        from ..models import QuestoesGeradasCache
        db = SessionLocal()
        try:
            row = db.get(QuestoesGeradasCache, chave)
            if row is None:
                row = QuestoesGeradasCache(hash=chave); db.add(row)
            row.dados = _json.dumps(resultado, ensure_ascii=False)
            row.ultimo_uso = datetime.utcnow(); db.commit()
            # S-036: purga do vencido e teto de linhas (uso mais antigo
            # sai primeiro; a linha recem-gravada e a mais recente).
            corte = datetime.utcnow() - timedelta(days=_CACHE_DB_TTL_DIAS)
            db.query(QuestoesGeradasCache).filter(
                QuestoesGeradasCache.ultimo_uso < corte,
                QuestoesGeradasCache.hash != chave).delete(
                    synchronize_session=False)
            excesso = db.query(QuestoesGeradasCache).count() - _CACHE_DB_MAX
            if excesso > 0:
                velhas = (db.query(QuestoesGeradasCache.hash)
                          .filter(QuestoesGeradasCache.hash != chave)
                          .order_by(QuestoesGeradasCache.ultimo_uso.asc(),
                                    QuestoesGeradasCache.criado_em.asc())
                          .limit(excesso).all())
                db.query(QuestoesGeradasCache).filter(
                    QuestoesGeradasCache.hash.in_(
                        [h for (h,) in velhas])).delete(
                            synchronize_session=False)
            db.commit()
        finally:
            db.close()
    except Exception:
        pass


def _fatias(texto: str, labels: list[str]) -> list[str]:
    """Fatias pequenas do texto selecionado (~3,5k caracteres), uma por
    chamada: prompt curto = resposta em segundos. Antes ia o art. 5º
    inteiro (17k) + art. 37 (14k) numa chamada só de 5 questões."""
    linhas = [l for l in texto.split("\n") if l.strip()]
    fatias, cur, tam = [], [], 0
    for l in linhas:
        cur.append(l); tam += len(l) + 1
        if tam >= 6000:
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
    """Estratégia para a camada grátis do Gemini (RPM baixo): POUCAS
    chamadas — 1 chamada gera até 5 questões (10 = 2 chamadas, 20 = 4),
    sequenciais, nunca 5 em paralelo (era isso que estourava 429 e cada
    chamada repetia 6x dormindo: 282s para entregar 1 de 5 ao vivo).
    Prompt enxuto com fatia sorteada do texto, saída JSON curta, cache
    persistente por seleção. Entrega cada lote assim que fica pronto."""
    if not (1 <= quantidade <= 20):
        raise ValueError("Quantidade inválida: escolha 5, 10 ou 20.")
    texto, labels, missing = extract_selected(law_text, selection)
    if not texto.strip():
        raise ValueError(f"Não encontrei os artigos selecionados neste texto ({', '.join(missing) or selection}).")
    if len(texto) > 90000:
        raise ValueError("Artigos demais para gerar de uma vez. Selecione menos artigos ou trechos menores.")
    chave = hashlib.sha256(
        f"conferida-v2|{law_title}|{selection.strip().lower()}|{quantidade}|"
        f"{hashlib.sha256(texto.encode()).hexdigest()}".encode()).hexdigest()
    if not novo and not ja_tem:
        hit = _CACHE.get(chave)
        resultado = hit[1] if hit and time.time() - hit[0] < _CACHE_TTL else _cache_db_get(chave)
        # S-403: cache fora do formato (lista/questions nao-lista,
        # legado/corrompido) vale miss e gera de novo — antes o
        # .get() numa lista derrubava a rota com AttributeError.
        if not isinstance(resultado, dict) \
                or not isinstance(resultado.get("questions"), list):
            resultado = None
        if resultado and resultado.get("questions"):
            # cache antigo não escapa da validação atual: questão com
            # artigo fora do trecho ou explicação incoerente descarta o
            # cache inteiro e gera de novo (nunca entrega a inválida).
            _conferidas: list[dict] = []
            # S-454: limite e o pedido, nao o tamanho do cache —
            # cache com mais questoes que o pedido (legado/
            # corrompido) nao casa a contagem e vale miss.
            _validar(resultado["questions"], _conferidas, set(),
                     quantidade, trecho=texto, labels=labels)
            if len(_conferidas) != len(resultado["questions"]):
                resultado = None
            else:
                resultado = {**resultado, "questions": _conferidas}
        if resultado and resultado.get("questions"):
            for q in resultado["questions"]:
                yield {"tipo": "questao", "question": q}
            # S-454: pedidas/entregues sao os reais, nao os gravados
            # no cache (podem mentir em cache legado/corrompido).
            yield {"tipo": "fim", **{k: resultado.get(k) for k in
                   ("labels", "missing", "provider", "aviso")},
                   "pedidas": quantidade,
                   "entregues": len(resultado["questions"]),
                   "cache": True}
            return
    if not ai_extract.available():
        raise ValueError("A geração por IA está indisponível agora. Use as questões do banco de inéditas ou tente de novo mais tarde.")
    fatias = _fatias(texto, labels)
    rng = random.Random()
    ordem = list(range(len(fatias))); rng.shuffle(ordem)
    seen = {re.sub(r"\W+", "", str(q.get("statement") or "").lower())
            for q in ja_tem or []}  # S-270: inteiro, sem corte de 120
    questions: list[dict] = []
    erros: list[str] = []
    lote_idx = 0
    # lotes sequenciais de até 5; no máximo 2 rodadas extras p/ completar
    while len(questions) < quantidade and lote_idx < (quantidade + 4) // 5 + 2:
        faltam = quantidade - len(questions)
        pedir = min(5, faltam)
        # fatia enxuta: junta fatias sorteadas até ~6k caracteres
        trecho, usado = "", 0
        while usado < len(ordem) and len(trecho) < 6000:
            trecho += ("\n" if trecho else "") + fatias[ordem[(lote_idx + usado) % len(ordem)]]
            usado += 1
        # S-124: candidatas extras na MESMA chamada (cota gratis baixa):
        # validacao/conferencia reprovarem algumas nao pode custar um
        # lote inteiro de chamadas novas nem entregar zero.
        candidatas_pedir = min(pedir + 3, 8)
        prompt = (f"Lei: {law_title} ({', '.join(labels)}). Gere exatamente {candidatas_pedir} questões "
                  f"inéditas no padrão da banca do edital somente sobre o trecho abaixo, cada uma sobre um ponto "
                  f"específico diferente dele.\n\n--- TRECHO ---\n{trecho[:6500]}")
        try:
            data = ai_extract.call_with_system(
                SYSTEM, [{"type": "text", "text": prompt}],
                max_tokens=700 * candidatas_pedir, timeout=75, rapido=True)
            antes = len(questions)
            candidatas: list[dict] = []
            _validar(data.get("questions") or [], candidatas, seen,
                     candidatas_pedir, trecho=texto, labels=labels)
            questions.extend(_conferir(trecho[:6500], candidatas)[:faltam])
            for i, q in enumerate(questions[antes:], start=antes):
                yield {"tipo": "questao", "question": _balancear(q, i, rng)}
            if len(questions) == antes:
                erros.append("IA devolveu questões inválidas, duplicadas ou reprovadas na conferência")
        except Exception as exc:
            erros.append(str(exc)[:200])
            if "429" in str(exc) or "limite" in str(exc).lower():
                break  # limite grátis: não martelar; entrega o parcial
        lote_idx += 1
        if len(questions) < quantidade:
            time.sleep(2)  # respiro entre chamadas na camada grátis
    if not questions:
        detalhe = erros[0] if erros else ""
        if "429" in detalhe or "limite" in detalhe.lower():
            raise ValueError("Limite da camada grátis da IA atingido agora (429). "
                             "Espere 1 minuto e toque de novo — seleções já geradas vêm do cache na hora.")
        raise ValueError("A IA não devolveu questões válidas desta vez. Tente de novo."
                         + (f" ({detalhe})" if detalhe else ""))
    aviso = ""
    if len(questions) < quantidade:
        aviso = (f"Pedi {quantidade} e a IA entregou {len(questions)} válidas"
                 + (" (limite da camada grátis)" if any("429" in e for e in erros) else "")
                 + f". Toque em Completar daqui a 1 minuto para gerar as {quantidade - len(questions)} que faltam.")
    resultado = {"questions": questions, "labels": labels, "missing": missing,
                 "provider": ai_extract.provider(), "pedidas": quantidade,
                 "entregues": len(questions), "aviso": aviso}
    if not ja_tem and len(questions) >= quantidade:
        _cache_mem_put(chave, resultado)
        _cache_db_put(chave, resultado)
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
