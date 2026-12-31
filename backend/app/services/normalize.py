"""Padroniza o texto vindo de qualquer fonte (PDF, Word, foto/OCR, TXT…)
antes de procurar questões. Não muda o conteúdo, só a forma:
  * caracteres "estranhos" (ligaduras, aspas, travessões, espaços especiais);
  * palavras quebradas com hífen no fim da linha;
  * marcadores de alternativa em formatos diferentes -> "A) texto";
  * alternativas na mesma linha ("a) x b) y c) z") -> uma por linha;
  * "Questão nº 5", "Q.5", "QUESTÃO-05" -> "QUESTÃO 5".
"""
import html as _html
import re
import unicodedata

# S-395: entidade HTML na importacao de texto (&sect;, &nbsp;,
# &amp;) vazava crua e grudava palavras. Decodifica UMA camada
# (so com ponto-e-virgula: "&" solto de "AT&T" nao e entidade);
# a segunda camada so resolve tipografica inequivoca
# (&amp;sect; -> §), nunca &amp;amp;->&amp; / &amp;lt;-><lt;
# virando & / < — isso seria decodificar demais o texto literal.
_ENTIDADE = re.compile(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);")
_TIPOGRAFICAS = {
    "nbsp", "sect", "ordm", "ordf", "deg", "middot", "bull",
    "ndash", "mdash", "hellip", "ldquo", "rdquo", "lsquo", "rsquo",
    "laquo", "raquo", "copy", "reg", "trade", "dagger", "Dagger",
    "permil", "prime", "Prime", "euro", "pound", "yen", "cent",
    "curren", "brvbar", "uml", "acute", "cedil", "macr", "shy",
    "sup1", "sup2", "sup3", "frac12", "frac14", "frac34", "iexcl",
    "iquest", "szlig", "times", "divide", "plusmn", "micro",
    "para", "not", "ne", "le", "ge", "infin", "minus", "rarr",
    "larr", "harr", "check", "cross",
}


def decodifica_entidade_tipografica(text: str) -> str:
    """Segunda camada: so entidade tipografica inequivoca.
    Usada tambem no html_to_text, onde o parser ja decodificou a
    primeira camada e &amp;sect; chega como &sect;."""
    if "&" not in text:
        return text

    def _segunda(m):
        corpo = m.group(0)[1:-1]
        if corpo.startswith("#"):
            try:
                n = int(corpo[2:], 16) if corpo[1] in "xX" \
                    else int(corpo[1:])
            except ValueError:
                return m.group(0)
            # numerica dupla so na faixa tipografica/latina
            return chr(n) if 160 <= n <= 255 or n in (
                8211, 8212, 8216, 8217, 8220, 8221, 8230, 8364) \
                else m.group(0)
        if corpo in _TIPOGRAFICAS or (
                len(corpo) > 3 and corpo[-3:] in (
                    "uml", "acute", "grave", "circ", "tilde", "cedil",
                    "ring", "elig", "slash")):
            return _html.unescape(m.group(0))
        return m.group(0)

    return _ENTIDADE.sub(_segunda, text)


def _decodifica_entidades(text: str) -> str:
    if "&" not in text:
        return text
    text = _ENTIDADE.sub(lambda m: _html.unescape(m.group(0)), text)
    return decodifica_entidade_tipografica(text)


_CHAR_MAP = {
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u00a0": " ", "\u2002": " ", "\u2003": " ", "\u2009": " ", "\u202f": " ",
    "\u200b": "", "\u00ad": "", "\ufeff": "",
    "\uf0b7": "•", "\u25cf": "•", "\u25aa": "•",
}

# alternativa no início da linha: "A)", "(A)", "a)", "A.", "A -", "A –", "[A]", "A:"
# S-456: "A] texto" (fecha-colchete) idem -- sem ele a prova
# inteira voltava found=0, embora "[A]"/"(A]" ja valessem.
# S-468: "A} texto" (fecha-chave) idem, inclusive "{A}".
# S-800: "A:texto" (dois-pontos sem espaco, extracao de PDF)
# idem ao "A: texto"; sem ele a prova inteira voltava found=0.
# So com letra apos os dois-pontos: "A:30" nao e alternativa.
_OPT_FORMS = re.compile(r"^\s*(?:[\(\[\{]\s*([A-Ea-e])\s*[\)\]\}]\s*|([A-Ea-e])\s*[\)\]\}]\s*|([A-Ea-e])\s*(?:[\.\-–—]\s+|:\s*(?=[A-Za-zÀ-ú])))(?=\S)")
# várias alternativas na mesma linha: "... b) texto c) texto"
_INLINE_OPT = re.compile(r"\s+[\(\[\{]?([B-Eb-e])\s*(?:[\)\]\}.]\s+|:\s*(?=[A-Za-zÀ-ú]))(?=\S)|\s+([B-Eb-e])\s*[-–—]\s+(?=\S)")  # S-468: fecha-chave inline; S-800: "b:texto" inline idem
# S-457: "Questao n. 1"/"num. 1"/"numero 1" tambem sao cabeca
# (so "n.o" valia e as questoes fundiam numa so).
# S-469: "[Questao 1]" e "Questao #1" tambem sao cabeca (sem
# isso a prova voltava found=0); o "]" de fechamento e o "#"
# sao so formatacao da mesma cabeca.
# S-480: "Questao 1/60" (numero/total) idem: o "/total" e a
# posicao na prova e sujava o enunciado com "/60" na frente.
# S-493: "Questao 1 de 60" idem, mas so com separador/fim apos
# o total -- "Questao 1 de 2024, assinale..." e referencia no
# enunciado, nao posicao na prova.
# S-638: "Item 1." (prova de itens) tambem e cabeca; sem ela as
# questoes fundiam numa so. "Item correto: C" segue gabarito.
# S-589: "Q. 1" (ponto e espaco) e "Pergunta 1:" tambem sao
# cabeca, como "Q.1"/"Questao 1" ja eram; sem elas a prova
# voltava sem as questoes numeradas. A matriz "Q. 1: B" segue
# sendo gabarito (guarda _MATRIX_LINE abaixo).
_Q_FORMS = re.compile(
    r"^\s*\[?\s*(?:(?:QUEST[ÃA]O|Quest[ãa]o|(?i:pergunta|item))\s*(?:(?i:n\.?\s*[ºo°]|num\.|n[úu]mero|n\.))?\s*[\.\-–—#]?\s*|Q(?:\.\s*|\s)?)(\d{1,4})\b(?:\s*/\s*\d{1,4}|\s+de\s+\d{1,4}(?=\s*(?:[\.\-–—:\)\]]|$)))?(?:\s*\])?"
)
_MATRIX_LINE = re.compile(r"^\s*Q(?:\.\s*|\s)?\d{1,4}\s*[:\-–—=→]\s*[A-E]\b")  # S-447; S-589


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
        letter = (im.group(1) or im.group(2)).upper()
        if letter != expected:
            continue
        # S-275: "alinea b) do inciso I e a alinea c)..." e referencia
        # interna na prosa, nao alternativa — a guarda do par (S-256)
        # nao cobria divisao em 3+ e as B/C reais eram engolidas.
        antes = rest[max(0, im.start() - 24):im.start()].lower()
        if re.search(r"(al[ií]nea|inciso|artigo|par[áa]grafo|item|letra)\s*$",
                     antes):
            continue
        out[-1] += rest[pos:im.start()]
        out.append(f"{letter}) ")
        pos = im.end()
        expected = chr(ord(letter) + 1)
    out[-1] += rest[pos:]
    return out


def _letra_opcao(line: str) -> str:
    m = _OPT_FORMS.match(line or "")
    return (m.group(1) or m.group(2) or m.group(3)).upper() if m else ""


def _par_corroborado(par: list[str], anterior: str, proxima: str) -> bool:
    """S-256: divisao de exatamente 2 alternativas na linha (A+B, C+D)
    so vale com corroboracao do contexto, senao referencia interna em
    prosa ("A) conforme a alinea b) do artigo") viraria alternativa
    falsa e deslocaria a sequencia. Corrobora: linha seguinte comeca
    na letra apos o par, alternativa anterior e a letra antes do par,
    ou o par e A) Certo B) Errado."""
    primeira, segunda = _letra_opcao(par[0]), _letra_opcao(par[1])
    if not primeira or not segunda:
        return False
    # S-279: "Certo."/"Errado," com pontuacao tambem corrobora o par.
    textos = [re.sub(r"^[A-E]\)\s*", "", t).strip().lower().rstrip(".,;:!?")
              for t in par]
    if (primeira, segunda) == ("A", "B") and textos in (
            ["certo", "errado"], ["verdadeiro", "falso"]):  # S-371
        return True
    if anterior and ord(anterior) == ord(primeira) - 1:
        return True
    prox = _letra_opcao(proxima)
    return bool(prox) and ord(prox) == ord(segunda) + 1


def normalize_text(text: str) -> str:
    if not text:
        return ""
    # S-788: cabeca ordinal ("1ª questão.", "Questão 1ª.") idem a
    # "QUESTÃO 1"; sem isso o NFKC vira "ª" em "a", nenhuma cabeca
    # casa e a prova inteira volta found=0. Antes do NFKC, pois so
    # o ª/º prova o ordinal ("1a questao" pode ser subitem).
    # Linha de gabarito ("1ª questão: B") nao vira questao.
    text = re.sub(
        r"(?im)^[ \t]*(?:(\d{1,4})\s*[ªº]\s*quest[ãa]o"
        r"|quest[ãa]o\s+(\d{1,4})\s*[ªº])"
        r"(?=\s*(?:[\.\-–—:\)\]]|$)|[ \t]+[A-ZÀ-Ú])"
        r"(?!\s*[:\-–—]?\s*[A-E]\s*(?:\n|$))",
        lambda m: f"QUESTÃO {m.group(1) or m.group(2)}", text)
    # S-812: ordinal feminino sem a palavra questao ("1ª) ...",
    # "2ª. ...") idem; o S-788 so cobria com "questao" e o NFKC
    # vira "ª" em "a" sem marcador (o "1º)"/"1o)" ja valia).
    # Linha de gabarito ("1ª) B") nao vira questao.
    text = re.sub(
        r"(?im)^[ \t]*(\d{1,4})\s*ª\s*([\.\)\-–—:\]])"
        r"(?!\s*(?:[A-E]|CERTO|ERRADO)\s*(?:\n|$))",
        lambda m: f"QUESTÃO {m.group(1)}{m.group(2)}", text)
    # S-789: alternativa circulada no inicio da linha ("Ⓐ texto")
    # idem a "A) texto"; sem isso o NFKC vira "Ⓐ" em "A" sem
    # marcador e a questao some grudada no enunciado.
    def _circulada(m):
        c = m.group(2)
        letra = chr(ord("A") + (ord(c) - 0x24B6 if c <= "Ⓔ"
                                else ord(c) - 0x24D0))
        return f"{m.group(1)}{letra}) "
    text = re.sub(r"(?m)^([ \t]*(?:[•\*·\-]\s*)?)([Ⓐ-Ⓔⓐ-ⓔ])\s*",
                  _circulada, text)
    text = _decodifica_entidades(unicodedata.normalize("NFKC", text))
    for k, v in _CHAR_MAP.items():
        text = text.replace(k, v)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n")
    # palavra quebrada: "consti-\ntucional" -> "constitucional";
    # S-339: composta com prefixo ("pos-\ngraduacao") mantem o hifen.
    _prefixos = {"pos", "pós", "pre", "pré", "pro", "pró", "anti", "contra",
                 "infra", "intra", "inter", "multi", "semi", "sub", "super",
                 "supra", "ultra", "vice", "ex", "bem", "mal", "recem",
                 "recém", "alem", "além", "aquem", "aquém", "auto", "co"}
    def _junta(m):
        esquerda = re.search(r"([A-Za-záéíóúâêôãõçÁÉÍÓÚÂÊÔÃÕÇ]+)$", m.group(1))
        if esquerda and esquerda.group(1).lower() in _prefixos:
            return m.group(1) + "-" + m.group(2)
        return m.group(1) + m.group(2)
    text = re.sub(r"([a-záéíóúâêôãõçA-ZÁÉÍÓÚÂÊÔÃÕÇ]+)-\n([a-záéíóúâêôãõçA-ZÁÉÍÓÚÂÊÔÃÕÇ])", _junta, text)
    # S-256: prepara as linhas antes para a divisao de 2 alternativas
    # enxergar a vizinha (corroboracao em _par_corroborado).
    preparadas: list[str] = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        # S-590: caixinha MARCADA antes da letra ("- [x] B) ...",
        # "☑ B) ...", "(x) B) ...", "✓ B) ...") e o gabarito
        # destacado da prova respondida/comentada: vira o
        # destaque "B) ✓ texto" que o parser ja le (unico vale,
        # varios = ambiguo sem gabarito, S-355). Sem isso a
        # alternativa sumia grudada na anterior. So com marcador
        # de alternativa logo depois da marca.
        _marcada = re.match(
            r"^(?:[•\*·\-]\s*)?(?:\[x\]|\(x\)|☑|☒|✓|✔)\s*"
            r"([\(\[]?[A-Ea-e]\s*[\)\].])\s*(.*)$", line, re.IGNORECASE)
        if _marcada:
            line = (f"{_marcada.group(1).replace(' ', '')} "
                    f"✓ {_marcada.group(2)}")
        # bullets antes da alternativa: "• A) ..." / "- (A) ..." / "- **A)** ..."
        # (S-177: o hifen prometido no comentario faltava na regex)
        # S-445: caixinha de marcar antes da letra ("☐ A) ...",
        # "○ B) ...", "( ) C) ...", "- [ ] D) ...") e so
        # formatacao, como o bullet; sem tira-la a prova
        # inteira voltava found=0. So com letra de alternativa
        # logo depois: caixinha solta no texto fica.
        line = re.sub(r"^(?:[•\*·\-]\s*(?:☐|□|○|◯|▢|\(\s*\)|\[\s*\])?\s*"
                      r"|(?:☐|□|○|◯|▢|\(\s*\)|\[\s*\])\s*)"
                      r"(?=[\(\[]?[A-Ea-e]\s*[\)\]]|\*\*[A-Ea-e])", "", line)
        # S-355: marcador em negrito markdown ("**A)** texto", "**A.** texto",
        # "**A**) texto") e so formatacao do marcador, nao gabarito
        # destacado: o negrito fecha logo apos o marcador. Antes virava
        # "A) ✓ ** texto" em TODAS as alternativas e o parser inventava
        # o gabarito A. Negrito comum ("**Considere**", "**A** lei") nao
        # casa: exige letra A-E isolada + pontuacao de marcador.
        _marc = re.match(r"^\*\*\s*([\(\[]?[A-Ea-e]\s*[\)\].])\*\*\s*(.*)$", line) \
            or re.match(r"^\*\*\s*([A-Ea-e])\*\*\s*([\)\].])\s*(.*)$", line)
        if _marc:
            _resto = re.sub(r"\s*\*\*$", "", _marc.group(_marc.lastindex))
            line = " ".join(p for p in (
                "".join(_marc.groups()[:-1]).replace(" ", ""), _resto) if p)
        else:
            # negrito de Markdown em volta da alternativa inteira:
            # "**C) texto**" = gabarito destacado -> vira "C) ✓ texto"
            line = re.sub(r"^\*\*\s*([\(\[]?[A-Ea-e]\s*[\)\].])\s*", r"\1 ✓ ", line)
            # S-177 (L20): fecha o negrito da alternativa ("**C) texto**"
            # deixava o "**" final grudado no texto da opcao)
            line = re.sub(r"\s*\*\*$", "", line) if re.match(r"^[A-Ea-e][\)\]] ✓ ", line) else line
        # S-371: "( ) Verdadeiro ( ) Falso" inline ou "( ) Verdadeiro"
        # em linhas vira alternativa A/B; sem isso a questao fundia
        # com a seguinte. So a linha inteira nesse formato.
        _vf = re.fullmatch(
            r"\(\s*\)\s*(Verdadeiro|Certo)\s*\(\s*\)\s*(Falso|Errado)\.?",
            line, re.IGNORECASE)
        if _vf:
            preparadas.append(f"A) {_vf.group(1).capitalize()}")
            line = f"B) {_vf.group(2).capitalize()}"
        else:
            _vf1 = re.fullmatch(
                r"\(\s*\)\s*(Verdadeiro|Falso|Certo|Errado)\.?",
                line, re.IGNORECASE)
            if _vf1:
                letra = "A" if _vf1.group(1).lower() in (
                    "verdadeiro", "certo") else "B"
                line = f"{letra}) {_vf1.group(1).capitalize()}"
        qm = _Q_FORMS.match(line)
        if qm and not _MATRIX_LINE.match(line):  # "Q001: B" é gabarito, não questão
            line = f"QUESTÃO {int(qm.group(1))}{line[qm.end():]}"
        preparadas.append(line)
    out: list[str] = []
    anterior = ""
    for i, line in enumerate(preparadas):
        divididas = _fix_options(line)
        if len(divididas) == 2:
            proxima = next((l for l in preparadas[i + 1:] if l.strip()), "")
            if not _par_corroborado(divididas, anterior, proxima):
                divididas = [line]
        out.extend(divididas)
        for l in divididas:
            letra = _letra_opcao(l)
            if letra:
                anterior = letra
            elif l.strip():
                anterior = ""
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
