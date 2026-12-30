"""Curadoria do acervo: disciplinas do edital, limpeza de cabeçalho/rodapé,
validação de qualidade e chave de duplicata.

Usado na importação (cada questão nova) e no saneamento do acervo existente.
"""
import re
import unicodedata

A_CLASSIFICAR = "A classificar"

# Ordem e nomes exatos do edital do Técnico da Defensoria (DPE-PB / FCC)
EDITAL = [
    "Língua Portuguesa",
    "Legislação da Defensoria",
    "Conhecimentos Jurídicos e Institucionais",
    "Administração Pública Aplicada às Defensorias",
    "Direito do Consumidor",
    "Direito Constitucional",
    "Direito Administrativo",
    "Direitos Humanos",
    "Direito da Criança e do Adolescente",
    "Direito do Idoso",
    "Direito da Pessoa com Deficiência",
    "Direito da Mulher",
    "Direito da Pessoa em Situação de Rua",
]
GRUPOS_VULNERAVEIS = EDITAL[8:]
TODAS = EDITAL + [A_CLASSIFICAR]

# Fora do edital DPE-PB (confirmado por Jon): continua no banco, só sai
# da EXPERIÊNCIA do preset dpe-pb (exibição/contagem). Denylist explícita
# e canonicalizada — nunca apaga nem altera dado.
FORA_DO_EDITAL_DPE = {"direito previdenciario"}


def fora_do_edital_dpe(subject: str | None) -> bool:
    return norm(disciplina_canonica(subject)) in FORA_DO_EDITAL_DPE

# Apelidos gravados por importações diferentes para a MESMA disciplina do
# edital (ex.: oficiais entram como "Português", o material como "Língua
# Portuguesa"). Sem canonicalizar, cada tela contava um número: a mesma
# matéria aparecia duas vezes e os totais de tópicos não batiam entre si.
_APELIDOS_DISCIPLINA = {
    "portugues": "Língua Portuguesa",
    "lingua portuguesa": "Língua Portuguesa",
    "legislacao da defensoria": "Legislação da Defensoria",
    "legislacao": "Legislação da Defensoria",
    "conhecimentos juridicos e institucionais": "Conhecimentos Jurídicos e Institucionais",
    "conhecimentos juridicos": "Conhecimentos Jurídicos e Institucionais",
    "administracao publica aplicada as defensorias": "Administração Pública Aplicada às Defensorias",
    "administracao publica aplicada a defensoria": "Administração Pública Aplicada às Defensorias",
    "administracao publica": "Administração Pública Aplicada às Defensorias",
    "administracao": "Administração Pública Aplicada às Defensorias",
    "direito do consumidor": "Direito do Consumidor",
    "consumidor": "Direito do Consumidor",
    "direito constitucional": "Direito Constitucional",
    "constitucional": "Direito Constitucional",
    "direito administrativo": "Direito Administrativo",
    "administrativo": "Direito Administrativo",
    "direitos humanos": "Direitos Humanos",
    "direito da crianca e do adolescente": "Direito da Criança e do Adolescente",
    "crianca e adolescente": "Direito da Criança e do Adolescente",
    "crianca e do adolescente": "Direito da Criança e do Adolescente",
    "eca": "Direito da Criança e do Adolescente",
    "direito do idoso": "Direito do Idoso",
    "idoso": "Direito do Idoso",
    "direito da pessoa com deficiencia": "Direito da Pessoa com Deficiência",
    "pessoa com deficiencia": "Direito da Pessoa com Deficiência",
    "direito da mulher": "Direito da Mulher",
    "mulher": "Direito da Mulher",
    "direito da pessoa em situacao de rua": "Direito da Pessoa em Situação de Rua",
    "pessoa em situacao de rua": "Direito da Pessoa em Situação de Rua",
    "situacao de rua": "Direito da Pessoa em Situação de Rua",
}
# Rótulos que significam "sem classificação" (disciplina ou tópico).
_SEM_CLASSIFICACAO = {
    "", "a classificar", "nao classificado", "nao classificada",
    "sem classificacao", "sem assunto", "sem topico", "geral", "outros",
    "outras", "diversos",
}


def eh_sem_classificacao(rotulo: str | None) -> bool:
    return norm(rotulo) in _SEM_CLASSIFICACAO


def disciplina_canonica(subject: str | None) -> str:
    """Nome único da disciplina para contagem/exibição. Apelido conhecido
    vira o nome do edital; sem classificação vira 'A classificar'; rótulo
    desconhecido é mantido como está (nunca inventa disciplina)."""
    if eh_sem_classificacao(subject):
        return A_CLASSIFICAR
    return _APELIDOS_DISCIPLINA.get(norm(subject), (subject or "").strip())


# Formas com acento como os rótulos foram gravados de fato (o SQL compara
# minúsculas, mas não ignora acento).
_FORMAS_DISCIPLINA = {
    "Língua Portuguesa": ["Português", "Língua Portuguesa", "Portugues"],
    "Legislação da Defensoria": ["Legislação", "Legislacao"],
    "Administração Pública Aplicada às Defensorias":
        ["Administração Pública", "Administração", "Administracao Publica"],
    "Direito Constitucional": ["Constitucional"],
    "Direito Administrativo": ["Administrativo"],
    "Direito da Criança e do Adolescente":
        ["Criança e Adolescente", "Criança e do Adolescente"],
    "Direito do Idoso": ["Idoso"],
    "Direito da Pessoa com Deficiência": ["Pessoa com Deficiência"],
    "Direito da Mulher": ["Mulher"],
    "Direito da Pessoa em Situação de Rua":
        ["Pessoa em Situação de Rua", "Situação de Rua"],
    "Direito do Consumidor": ["Consumidor"],
    "Conhecimentos Jurídicos e Institucionais": ["Conhecimentos Jurídicos"],
}


def apelidos_da_disciplina(canonica: str) -> list[str]:
    """Todos os rótulos crus que representam a disciplina canônica
    (para filtrar no banco sem perder as importações antigas)."""
    alvo = disciplina_canonica(canonica)
    rotulos = {alvo}
    rotulos.update(a for a, c in _APELIDOS_DISCIPLINA.items() if c == alvo)
    rotulos.update(_FORMAS_DISCIPLINA.get(alvo, []))
    if alvo == A_CLASSIFICAR:
        rotulos.update(_SEM_CLASSIFICACAO)
        rotulos.update({"Não classificado", "Não classificada",
                        "Sem classificação"})
    return sorted(rotulos)

# Variantes reais do mesmo assunto gravadas por importações/fontes
# diferentes. Canonicalizar é só exibição/contagem: nenhum dado é
# apagado ou reescrito por esta tabela.
_APELIDOS_TOPICO = {
    "servidores publicos lei 8 112 1990": "Servidores públicos (Lei 8.112/1990)",
    "servidores publicos lei 8112 1990": "Servidores públicos (Lei 8.112/1990)",
    "planejamento estrategico e gestao por resultados": "Planejamento estratégico e gestão por resultados",
    "planejamento estrategico": "Planejamento estratégico e gestão por resultados",
    "direitos humanos fundamentos e tratados": "Fundamentos e tratados de direitos humanos",
    "fundamentos e tratados de direitos humanos": "Fundamentos e tratados de direitos humanos",
    "eca": "ECA — direitos da criança e do adolescente",
    "crianca e adolescente": "ECA — direitos da criança e do adolescente",
    "crianca e do adolescente": "ECA — direitos da criança e do adolescente",
    "estatuto da pessoa com deficiencia lbi": "LBI — direitos da pessoa com deficiência",
    "direitos das pessoas com deficiencia": "LBI — direitos da pessoa com deficiência",
    "direitos para pessoas com deficiencia": "LBI — direitos da pessoa com deficiência",
    "direito da pessoa com deficiencia": "LBI — direitos da pessoa com deficiência",
    "pessoa com deficiencia": "LBI — direitos da pessoa com deficiência",
    "situacao de rua": "População em situação de rua: direitos",
    "pessoa em situacao de rua": "População em situação de rua: direitos",
}


def topico_canonico(subject: str | None, topic: str | None) -> str:
    """Tópico único para contagem. 'Não classificado', vazio e tópico igual
    ao nome da disciplina (importador gravava topic=subject) são o mesmo
    balde honesto: 'A classificar' — não são tópicos de verdade."""
    if eh_sem_classificacao(topic):
        return A_CLASSIFICAR
    apelido = _APELIDOS_TOPICO.get(norm(topic))
    if apelido:
        return apelido
    if norm(topic) in _APELIDOS_DISCIPLINA or norm(topic) == norm(subject):
        return A_CLASSIFICAR
    if disciplina_canonica(topic) == disciplina_canonica(subject) \
            and norm(topic) in _APELIDOS_DISCIPLINA:
        return A_CLASSIFICAR
    return (topic or "").strip()


def rotulos_sem_topico() -> list[str]:
    """Rótulos crus que contam como 'sem tópico' num filtro SQL."""
    return sorted(_SEM_CLASSIFICACAO | set(_APELIDOS_DISCIPLINA))


def norm(text: str | None) -> str:
    """minúsculas, sem acento, sem pontuação e sem espaços extras."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# --------------------------------------------------------------- disciplinas
# Regras aplicadas sobre texto normalizado (sem acento). A ordem importa:
# grupos vulneráveis antes das matérias gerais (ex.: "Direitos Humanos - Estatuto
# do Idoso" vai para Direito do Idoso).
_REGRAS: list[tuple[str, list[str]]] = [
    ("Direito da Pessoa em Situação de Rua", [r"situacao de rua", r"populacao de rua", r"pop rua", r"(?<!\d)(?:7 ?053)(?!\d)"]),
    ("Direito do Idoso", [r"\bidos[oa]s?\b", r"pessoa idosa", r"(?<!\d)(?:10 ?741)(?!\d)"]),
    ("Direito da Pessoa com Deficiência", [r"deficiencia", r"\bpcd\b", r"(?<!\d)(?:13 ?146)(?!\d)", r"\blbi\b"]),
    ("Direito da Criança e do Adolescente", [r"\bcrianca", r"\badolescen", r"\beca\b", r"(?<!\d)(?:8 ?069)(?!\d)"]),
    ("Direito da Mulher", [r"\bmulher", r"maria da penha", r"(?<!\d)(?:11 ?340)(?!\d)", r"violencia domestica", r"feminicidio"]),
    ("Direito do Consumidor", [r"consumidor", r"\bcdc\b", r"(?<!\d)(?:8 ?078)(?!\d)", r"\bfornecedor"]),
    ("Língua Portuguesa", [r"portugues", r"gramatica", r"interpretacao de texto", r"\bcrase\b", r"concordancia",
                           r"regencia", r"pontuacao", r"ortografia", r"\bsintaxe\b", r"compreensao de texto"]),
    ("Legislação da Defensoria", [r"\blc ?80\b", r"lei complementar (n )?80\b", r"(?<!\d)(?:80 1994)(?!\d)", r"(?<!\d)(?:80 94)(?!\d)\b",
                                  r"\blc ?205\b", r"(?<!\d)(?:205 2024)(?!\d)", r"\blc ?58\b", r"(?<!\d)(?:58 2003)(?!\d)",
                                  r"lei organica da defensoria", r"\blegislacao\b"]),
    ("Direitos Humanos", [r"direitos humanos", r"san jose", r"convencao americana", r"declaracao universal",
                          r"\bdudh\b", r"interamerican"]),
    ("Direito Administrativo", [r"direito administrativo", r"\badministrativ", r"licitac", r"(?<!\d)(?:14 ?133)(?!\d)",
                                r"(?<!\d)(?:8 ?112)(?!\d)", r"improbidade", r"servidor(es)? public"]),
    ("Administração Pública Aplicada às Defensorias", [r"administracao", r"orcament", r"financeir",
                                                       r"gestao public", r"planejamento"]),
    ("Direito Constitucional", [r"constitu", r"\bcf\b", r"cf 88"]),
    ("Conhecimentos Jurídicos e Institucionais", [r"institucion", r"conhecimentos juridicos", r"nocoes de direito",
                                                  r"\betica\b"]),
]
_REGRAS_C = [(nome, [re.compile(p) for p in pads]) for nome, pads in _REGRAS]

# Rótulos que são lixo de PDF (cabeçalho, título de simulado, instruções) e nunca disciplina
_LIXO = re.compile(r"duracao|tempo de prova|simulado|pagina|\bfolha\b|instruc|gabarito|cargo|caderno|"
                   r"\bprova\b|\bprovas\b|\bfcc\b|\bdpe\b|\btecnico\b|candidato|boa sorte|total de questoes|"
                   r"\bpesos?\b|especialidade|estado da paraiba", re.IGNORECASE)


def limpar_rotulo(label: str | None) -> str:
    """'Língua Portuguesa / Total De Questões Pesos Das Provas' -> 'Língua Portuguesa'.
    Mantém só os pedaços do rótulo que não são lixo de cabeçalho."""
    partes = [p.strip() for p in re.split(r"\s*[/|•]\s*|\s+[–—-]\s+", label or "") if p.strip()]
    boas = [p for p in partes if not _LIXO.search(norm(p))]
    return " - ".join(boas)


def _match(texto_norm: str) -> str | None:
    for nome, pads in _REGRAS_C:
        if any(p.search(texto_norm) for p in pads):
            return nome
    return None


def is_label_lixo(label: str | None) -> bool:
    return bool(_LIXO.search(norm(label)))


def disciplina_do_rotulo(label: str | None) -> str | None:
    """Disciplina do edital correspondente a um rótulo, ou None se não dá para dizer."""
    if not label or is_label_lixo(label):
        return None
    if label in EDITAL:
        return label
    return _match(norm(label))


# Leis próprias dos grupos vulneráveis citadas no enunciado: decidem a disciplina
# mesmo quando o rótulo antigo era genérico ("Legislação", "Direitos Humanos"...)
_LEIS_GRUPOS = [
    ("Direito da Pessoa em Situação de Rua", re.compile(r"situacao de rua|populacao de rua|decreto (n )?(?<!\d)(?:7 ?053)(?!\d)")),
    ("Direito do Idoso", re.compile(r"estatuto d[ao] (pessoa )?idos|(?<!\d)(?:10 ?741)(?!\d)")),
    ("Direito da Pessoa com Deficiência", re.compile(r"estatuto da pessoa com deficiencia|(?<!\d)(?:13 ?146)(?!\d)|\blbi\b|pessoa com deficiencia")),
    ("Direito da Criança e do Adolescente", re.compile(r"\beca\b|estatuto da crianca|(?<!\d)(?:8 ?069)(?!\d)")),
    ("Direito da Mulher", re.compile(r"maria da penha|(?<!\d)(?:11 ?340)(?!\d)|feminicidio|violencia domestica")),
]


def disciplina_explicita(statement: str | None) -> str | None:
    """Disciplina declarada no prefixo do enunciado ("Direito Constitucional
    - Direitos fundamentais - ..."). É a fonte mais confiável: parte do
    acervo foi gravada com subject de outra matéria e o filtro por
    disciplina misturava Constitucional/Defensoria em Administrativo."""
    st = (statement or "").strip()
    for nome in sorted(EDITAL, key=len, reverse=True):
        if st.startswith((nome + " - ", nome + " \u2013 ", nome + " \u2014 ")):
            return nome
    return None


def corrigir_disciplina(subject, topic, statement):
    """(subject, topic) corrigidos pelo prefixo explícito, sem tocar no
    banco: quem lê aplica. Sem prefixo, devolve como veio."""
    explicita = disciplina_explicita(statement)
    if not explicita:
        # S-008: prefixo explicito fora do edital tambem manda na
        # leitura — sem isso, questao "Direito Previdenciario - ..."
        # gravada com subject de outra materia aparecia/contava como
        # essa materia na experiencia DPE-PB. So leitura: classificar()
        # e o dado gravado nao mudam.
        st = (statement or "").strip()
        for nome in ("Direito Previdenciário", "Direito Previdenciario"):
            if st.startswith((nome + " - ", nome + " \u2013 ",
                              nome + " \u2014 ")):
                explicita = "Direito Previdenciário"
                break
    if not explicita or explicita == subject:
        return subject, topic
    resto = (statement or "").strip()[len(explicita) + 3:]
    topico = resto.split(" - ")[0].strip()
    return explicita, (topico if topico and len(topico) <= 90 else topic)


def classificar(subject: str | None, topic: str | None, statement: str | None,
                generico: bool = False) -> str:
    """Disciplina do edital para a questão; 'A classificar' se nada se encaixa.
    Ordem: grupo vulnerável no rótulo > lei de grupo vulnerável no enunciado >
    demais matérias pelo rótulo > demais matérias pelo enunciado."""
    if generico:
        # Ciclo 53: conta generica preserva a disciplina que o usuario
        # cadastrou/importou -- taxonomia DPE nao renomeia nem descarta
        # materia de outro concurso (Matematica, Penal, Historia...).
        rotulo = limpar_rotulo(subject)
        if rotulo and not eh_sem_classificacao(rotulo) and not is_label_lixo(rotulo):
            return rotulo[:160]
        return A_CLASSIFICAR
    explicita = disciplina_explicita(statement)
    if explicita:
        return explicita
    partes = [limpar_rotulo(x) for x in (subject, topic) if x]
    partes = [x for x in partes if x]
    rotulo = _match(norm(" ".join(partes))) if partes else None
    if rotulo in GRUPOS_VULNERAVEIS or rotulo == "Língua Portuguesa":
        return rotulo
    st = norm(statement)
    for nome, pad in _LEIS_GRUPOS:
        if pad.search(st):
            return nome
    return rotulo or _match(st) or A_CLASSIFICAR


# --------------------------------------------------------------- limpeza
# Pedaços de cabeçalho/rodapé que às vezes "grudam" no fim de uma alternativa/enunciado
_VAZAMENTO = re.compile(
    r"\s*(?:\bP[áa]g(?:ina)?\.?\s*\d+(?:\s*(?:de|/)\s*\d+)?\b"
    r"|\bSIMULADO\b|\bSimulado\s+(?:Integral|DPE|FCC|\d)"
    r"|\bDura[çc][ãa]o\s+Oficial\b|\bTempo\s+(?:de\s+prova|oficial)\b"
    r"|\bwww\.|https?://|\bTodos os direitos reservados\b|©|\bMaterial\s+(?:de uso\s+)?exclusivo\b"
    r"|\bDPE[-\s]?PB\s*[–—-]\s*T[ée]cnico\b|\bT[ÉE]CNICO DA DEFENSORIA\b).*$",
    re.IGNORECASE | re.DOTALL,
)
# Rodapés/cabeçalhos do PDF da DPE-PB que aparecem no meio do texto (quebra de página):
# removidos como trecho, sem cortar o resto do campo.
_RODAPES = re.compile(
    r"\s*(?:Defensoria\s+P[úu]blica\s+do\s+Estado\s+da\s+Para[íi]ba\s*[-–—|:]?\s*Cargo\s*:?\s*T[ée]cnico(?:\s+(?:Sem|sem|SEM)\s+Especialidade)?"
    r"|Cargo\s*:\s*T[ée]cnico(?:\s+Sem\s+Especialidade)?"
    r"|Total\s+de\s+Quest[õo]es(?:\s*/?\s*Pesos\s+das\s+Provas)?|Pesos\s+das\s+Provas"
    r"|\bP[áa]gina\s+\d+(?:\s*(?:de|/)\s*\d+)?\b"
    r"|Dura[çc][ãa]o\s+Oficial(?:\s+M[ée]dia)?(?:\s+M[íi]nima)?"
    r"|\d*\s*[A-Z]{3,}R?-(?:Conhec\.Gerais|Conhecimentos Gerais|AJD-|ATD-)\S*(?:\s+\d+)?"
    r"|\s+a a$)\s*",
    re.IGNORECASE)


# S-249: vazamento exige separador, letra MAIUSCULA ou "letra/
# alternativa X" explicito (mesmo criterio do ANSWER_INLINE do
# parsing). Sem isso, artigo "a"/conjuncao "e" apos resposta/
# alternativa/gabarito viravam gabarito vazado e o campo legitimo
# era truncado ("resposta a situacoes criticas" -> "deve apresentar").
_VAZOU_GABARITO = re.compile(
    r"\s*(?:quest[aã]o\s*\d+\s*,?\s*)?(?:tipo\s*\d+\s*\)?\s*[:\-–—]\s*)?"
    r"(?:alternativa(?:\s+correta)?|gabarito(?:\s+oficial)?|resposta(?:\s+correta)?)"
    r"(?:\s*[:\-–—]\s*(?:[eé]\s+)?(?:a\s+)?(?:letra\s*|alternativa\s*|op[cç][aã]o\s*)?\(?[A-Ea-e]\)?"
    r"|\s+(?:[eé]\s+)?(?:a\s+)?(?:letra|alternativa|op[cç][aã]o)\s+\(?[A-Ea-e]\)?"
    r"|\s+\(?((?-i:[A-E]))\)?)"
    r"(?![A-Za-zÀ-ú]).*$"
    r"|\s*coment[aá]rio\s*[:\-–—].*$", re.IGNORECASE | re.DOTALL)

_CONTAMINADO = re.compile(r"Tipo 001\): alternativa [A-E]\.", re.IGNORECASE)
_RODAPE_TRT = re.compile(r"\s+\d*\s*TRT\d+-.*$", re.IGNORECASE | re.DOTALL)


def descontaminar_enunciado(statement: str | None, topic: str | None = None) -> str:
    """Remove vazamento de gabarito/comentário da questão anterior grudado
    no início do enunciado (TRT17: ", Tipo 001): alternativa X. Questão
    oficial... QUESTÃO 18 - Administrativo - Servidores... <enunciado>").
    Mantém só o enunciado real, a partir do tópico declarado."""
    st = (statement or "").strip()
    if not _CONTAMINADO.search(st):
        return st
    marca = st.find("QUESTÃO ")
    if marca < 0:
        return st
    if topic:
        top = st.find(topic, marca)
        if top > marca:
            return st[top + len(topic):].strip()
    resto = re.sub(r"^QUESTÃO \d+ - [^-]+ - [^-]+ ", "", st[marca:])
    return resto.strip()


def limpar_alternativa(texto: str | None) -> str:
    """Tira rodapé de caderno grudado no fim da alternativa
    ("à - a - à 4 TRT17-Conhec.Básicos3" -> "à - a - à")."""
    return _RODAPE_TRT.sub("", (texto or "").strip()).strip()


def limpar_campo(texto: str | None, comentario: bool = False) -> str:
    t = re.sub(r"\s+", " ", texto or "").strip()
    if not comentario:
        t = limpar_alternativa(descontaminar_enunciado(t))
    if not comentario:
        m = _VAZOU_GABARITO.search(t)
        if m and m.start() >= 15:
            t = t[:m.start()].strip()
    t = re.sub(r"\s+", " ", _RODAPES.sub(" ", t)).strip()
    if comentario:
        return t
    m = _VAZAMENTO.search(t)
    if m and m.start() > 0:
        t = t[:m.start()]
    # S-203: separador solto de borda sai, mas sinal e conteudo:
    # "-5"/"–10" (negativo) e "|x|" (modulo) nao viram "5"/"x".
    t = t.strip()
    while t and t[0] in "|–—-":
        if t[0] in "-–" and len(t) > 1 and t[1].isdigit():
            break
        if t[0] == "|" and len(t) > 1 and (t[1].isalnum()
                                           or (t[1] in "-–" and len(t) > 2
                                               and t[2].isdigit())):
            break
        t = t[1:].strip()
    while t and t[-1] in "|–—-":
        if t[-1] == "|" and "|" in t[:-1]:
            break
        t = t[:-1].strip()
    return t


# --------------------------------------------------------------- validação
def comentario_truncado(texto: str) -> bool:
    raw = (texto or "").strip()
    # lista numerada sem o item 1: "('Eram dez horas'); 2) A expressão..." = início perdido
    if re.search(r"(?:^|[\s;.])2\)", raw) and not re.search(r"(?:^|[\s(;.:])1\)", raw):
        return True
    t = raw.lstrip(" \"“'«(")
    if not t:
        return False
    c = t[0]
    if c.isdigit() or c.isupper() or c in "§":
        return False
    if re.match(r"(?:art|arts|inc|al)\.\s*\d", t, re.IGNORECASE):
        return False  # "art. 5º..." começa com abreviação, não está cortado
    return True  # começa com minúscula ou pontuação = cortado no meio da frase


def avisos(q: dict) -> list[str]:
    """Problemas que NÃO tiram a questão do banco: só ganham o selo 'comentário a revisar'."""
    # S-196: questao/comentario malformado e aviso legivel, nao crash.
    bruto = q.get("explanation") if isinstance(q, dict) else None
    exp = bruto.strip() if isinstance(bruto, str) else ""
    if not exp:
        return ["sem comentário"]
    if comentario_truncado(exp):
        return ["comentário começa no meio da frase"]
    return []


def eh_certo_errado(opts) -> bool:
    """S-310: questao Certo/Errado com alternativas explicitas
    A) Certo / B) Errado (C/D/E vazias). Caixa e pontuacao final
    nao importam ("Certo.", "errado,"). Helper unico de parsing,
    curadoria e answer_key — antes cada um comparava o texto cru
    e "Certo." perdia o gabarito / virava "alternativas faltando".
    Fica aqui porque curadoria nao importa de parsing/answer_key
    (sem import circular)."""
    if not isinstance(opts, dict):
        return False
    def _norm(letra):
        valor = opts.get(letra)
        if not isinstance(valor, str):
            return ""
        return valor.strip().casefold().rstrip(".,;:!?").strip()
    # S-371: A) Verdadeiro / B) Falso e o mesmo item binario
    return ((_norm("A"), _norm("B")) in (("certo", "errado"),
                                         ("verdadeiro", "falso"))
            and not any(_norm(L) for L in "CDE"))


def problemas(q: dict) -> list[str]:
    """Só o que impede resolver a questão: enunciado, alternativas e gabarito.
    Aceita 5 alternativas (FCC), 4 (várias bancas) e Certo/Errado (A/B)."""
    r = []
    # S-196: enunciado nao-texto/questao nao-dict e problema legivel.
    stmt = q.get("statement") if isinstance(q, dict) else None
    if not isinstance(stmt, str):
        stmt = ""
    # S-201: tamanho cru deixava enunciado so de espacos (ou curto com
    # enchimento de espacos) passar como questao boa e irrespondivel.
    if len(stmt.strip()) < 15:
        r.append("enunciado vazio ou curto demais")
    if _VAZOU_GABARITO.search(stmt):
        r.append("enunciado com gabarito/comentário vazado")
    # S-160 (L17): questao legada/importada pode vir sem "options" ou
    # com options fora do formato; isso e problema legivel, nao KeyError.
    opts = q.get("options") if isinstance(q, dict) else None
    if not isinstance(opts, dict):
        opts = {}
    def _txt(letra):
        valor = opts.get(letra)
        return valor.strip() if isinstance(valor, str) else ""
    filled = [L for L in "ABCDE" if _txt(L)]
    certo_errado = eh_certo_errado(opts)  # S-310
    if not certo_errado and filled not in (list("ABCD"), list("ABCDE")):
        faltando = [L for L in "ABCDE" if L not in filled]
        r.append("alternativas faltando: " + ", ".join(faltando))
    # S-200: mesma alternativa em duas letras (A e B identicas,
    # gabarito A) passava como boa e quem marcava a copia errava
    # resposta textualmente certa. Acento/pontuacao preservados
    # (em Portugues sao a questao); so caixa/espacos ignorados.
    _por_texto: dict[str, list[str]] = {}
    for L in filled:
        _por_texto.setdefault(
            re.sub(r"\s+", " ", _txt(L)).casefold(), []).append(L)
    _duplicadas = sorted(L for letras in _por_texto.values()
                         if len(letras) > 1 for L in letras)
    if _duplicadas:
        r.append("alternativas duplicadas: " + ", ".join(_duplicadas))
    # S-196: gabarito legado minusculo valido nao e "sem gabarito"
    # (todas as outras vias normalizam); invalido segue problema.
    bruto = q.get("correct") if isinstance(q, dict) else None
    gab = bruto.strip().upper() if isinstance(bruto, str) else ""
    if gab not in tuple("ABCDE") or not _txt(gab):
        r.append("sem gabarito válido")
    return r


# --------------------------------------------------------------- recuperar comentário
_INICIO_COMENT = re.compile(
    r"(?:coment[aá]rios?|justificativa|explica[cç][aã]o|fundamenta[cç][aã]o|resolu[cç][aã]o|an[aá]lise)"
    r"(?:\s+(?:do\s+gabarito|da\s+quest[aã]o))?\s*[:\-–—]\s*"
    r"|(?:gabarito|resposta)(?:\s+(?:correta|comentado))?\s*[:\-–—]?\s*(?:letra\s+|alternativa\s+)?\(?[A-E]\)?\s*[\.\):\-–—]?\s*",
    re.IGNORECASE)
_FRONTEIRA = re.compile(r"(?:^|\n)\s*(?:quest[aã]o\s*\d+|\(?[Ee]\s*[\)\.\-–—][^\n]*)", re.IGNORECASE)


def _esp(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def recuperar_comentario(coment: str, fonte: str | None) -> str | None:
    """Comentário cortado no começo: acha o trecho no texto original do arquivo e volta
    até o marcador do comentário ('Comentário:', 'Gabarito: C.' ...) da mesma questão.
    Devolve o comentário completo ou None se não der para recuperar com segurança."""
    if not fonte or not coment:
        return None
    alvo = _esp(coment)[:60]
    if len(alvo) < 12:
        return None
    # procura o trecho tolerando quebras de linha/espaços diferentes
    pad = r"\s+".join(re.escape(w) for w in alvo.split(" "))
    m = re.search(pad, fonte)
    if not m:
        return None
    janela_ini = max(0, m.start() - 2500)
    antes = fonte[janela_ini:m.start()]
    # não atravessa o início da questão nem a alternativa E
    lim = 0
    for f in _FRONTEIRA.finditer(antes):
        lim = f.end()
    marcas = [x for x in _INICIO_COMENT.finditer(antes) if x.start() >= lim]
    inicio = marcas[-1].end() if marcas else lim
    prefixo = _esp(antes[inicio:])
    if not prefixo or len(prefixo) > 1500:
        return None
    novo = _esp(prefixo + " " + _esp(coment)) if not prefixo.endswith(("(", "'", '"')) else prefixo + _esp(coment)
    novo = re.sub(r"\s+([,.;:)])", r"\1", novo) if coment[:1] in ",.;:)" else novo
    return novo if not comentario_truncado(novo) else None


# --------------------------------------------------------------- duplicatas
_ROTULO_ITEM = re.compile(r"\b(?:item|questao|quest)\s+\d+\b")


def chave(statement: str, options: dict) -> str:
    """enunciado normalizado + alternativas. Remove 'Item N'/'Questão N' do enunciado,
    porque o mesmo texto aparece repetido só com esse número trocado."""
    st = _ROTULO_ITEM.sub(" ", norm(statement))
    st = re.sub(r"^\d+\s+", "", st)
    st = re.sub(r"\s+", " ", st).strip()
    return st + "||" + "|".join(norm(options.get(L)) for L in "ABCDE")


def opcoes_de(q) -> dict:
    return {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d, "E": q.option_e}
