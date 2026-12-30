"""Metadados de prova (Fase 1 "Provas anteriores FCC").

Cada questão pode carregar, além de disciplina/assunto/banca/ano que já
existiam: ``orgao``, ``cargo``, ``nivel`` (``medio`` | ``superior``) e
``fonte`` (``oficial_fcc`` | ``inedita`` | ``material_john``). Campo vazio
significa "não informado" — nunca inventamos etiqueta.

Migração idempotente na subida (o projeto não usa migrations): adiciona as
colunas que faltarem em ``questions`` e ``source_files`` com
``ALTER TABLE ... ADD COLUMN`` (equivalente ao ``IF NOT EXISTS``: só adiciona
se a coluna ainda não existir, conferido pelo inspector). Funciona em
Postgres (Supabase) e SQLite, sem apagar dados.

Backfill conservador (só preenche campo vazio, nunca sobrescreve etiqueta
já gravada, pode rodar em toda subida):
- questões do seed auditado (332) -> nivel=medio, fonte=material_john
  (é o material que o John já tinha, de nível médio do cargo dele);
- questões de arquivos ``lote-NN...`` (os lotes de questões inéditas
  gerados para o DPE-PB nível médio) -> nivel=medio, fonte=inedita;
- todo o resto fica vazio, sem chute.
"""
import re
import unicodedata

from sqlalchemy import String, cast, inspect, text, func
from sqlalchemy.orm import Session

from ..models import Question, SourceFile
from . import curadoria

NIVEIS = ("medio", "superior")
FONTES = ("oficial", "oficial_fcc", "inedita", "material", "material_john")
FONTES_OFICIAIS = ("oficial", "oficial_fcc")
FONTES_MATERIAL = ("material", "material_john")

# Nome do arquivo-marcador do seed (mesmo de services/seed.py).
SEED_NAME = "banco-questoes-deduplicado.json (acervo auditado)"
# Lotes de inéditas: lote-01-..., lote_03..., "lote 2 ..." etc.
LOTE_RE = re.compile(r"^lote[\s_\-]?\d+", re.IGNORECASE)

COLUNAS_QUESTIONS = {
    "orgao": "VARCHAR(160) DEFAULT ''",
    "cargo": "VARCHAR(160) DEFAULT ''",
    "nivel": "VARCHAR(20) DEFAULT ''",
    "fonte": "VARCHAR(30) DEFAULT ''",
}
COLUNAS_SOURCE_FILES = {
    "banca": "VARCHAR(80) DEFAULT ''",
    "ano": "INTEGER",
    "orgao": "VARCHAR(160) DEFAULT ''",
    "cargo": "VARCHAR(160) DEFAULT ''",
    "nivel": "VARCHAR(20) DEFAULT ''",
    "fonte": "VARCHAR(30) DEFAULT ''",
    "prova_oficial": "BOOLEAN DEFAULT FALSE",
}


def garantir_colunas(engine) -> None:
    """Adiciona as colunas de metadados se ainda não existirem (idempotente)."""
    insp = inspect(engine)
    tabelas = set(insp.get_table_names())
    with engine.begin() as con:
        for tabela, colunas in (("questions", COLUNAS_QUESTIONS),
                                ("source_files", COLUNAS_SOURCE_FILES)):
            if tabela not in tabelas:
                continue
            existentes = {c["name"] for c in insp.get_columns(tabela)}
            for nome, tipo in colunas.items():
                if nome not in existentes:
                    con.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {nome} {tipo}"))


def _sem_acento(valor: str) -> str:
    # S-207: campo nao-texto (item de catalogo malformado) vale vazio,
    # nao derruba a importacao oficial com TypeError.
    if not isinstance(valor, str):
        return ""
    return "".join(c for c in unicodedata.normalize("NFKD", valor)
                   if not unicodedata.combining(c)).strip().lower()


def normalizar_nivel(valor: str | None) -> str:
    """'médio'/'Medio' -> 'medio'. Vazio -> ''. Inválido -> ValueError."""
    v = _sem_acento(valor or "").replace(" ", "_")
    if not v:
        return ""
    if v in ("medio", "nivel_medio", "ensino_medio"):
        return "medio"
    if v in ("superior", "nivel_superior", "ensino_superior"):
        return "superior"
    raise ValueError("Nível inválido: use medio ou superior.")


def normalizar_fonte(valor: str | None) -> str:
    """Aceita apelidos ('oficial', 'inédita', 'material') e devolve o código."""
    v = _sem_acento(valor or "").replace(" ", "_").replace("-", "_")
    if not v:
        return ""
    apelidos = {
        "oficial_fcc": "oficial_fcc", "oficial": "oficial",
        "prova_oficial": "oficial", "fcc_oficial": "oficial_fcc",
        "inedita": "inedita", "ineditas": "inedita", "simulado": "inedita",
        "material_john": "material_john", "material": "material",
        "meu_material": "material",
    }
    if v in apelidos:
        return apelidos[v]
    raise ValueError("Fonte inválida: use oficial, inedita ou material.")


def limpar_texto(valor: str | None, limite: int) -> str:
    # S-207: nao-texto vale vazio (ver _sem_acento).
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:limite]


def montar_metadados(banca: str = "", ano=None, orgao: str = "", cargo: str = "",
                     nivel: str = "", fonte: str = "",
                     prova_oficial: bool = False) -> dict:
    """Normaliza/valida os metadados informados numa importação.

    Regra da fonte: explícita manda; senão, prova oficial marcada com banca
    FCC (ou banca não informada, contexto do app) -> oficial_fcc. Prova
    oficial de OUTRA banca não vira oficial_fcc (seria etiqueta errada):
    a fonte fica vazia. Sem metadados, tudo vazio = comportamento atual.
    """
    banca_limpa = limpar_texto(banca, 80)
    ano_int = None
    if ano not in (None, ""):
        # S-286: int("2_023") aceita underscore e bool/float viravam
        # ano; ano so vale inteiro de 4 digitos (texto ou int).
        if isinstance(ano, bool) or not re.fullmatch(r"\d{4}", str(ano).strip()):
            raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
        ano_int = int(str(ano).strip())
        if not 1900 <= ano_int <= 2100:
            raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
    fonte_norm = normalizar_fonte(fonte)
    # S-408: prova_oficial em texto ("false"/"nao") era truthy e
    # etiquetava material como oficial; so verdade explicita vale.
    if isinstance(prova_oficial, str):
        prova_oficial = _sem_acento(prova_oficial).strip() in (
            "true", "sim", "1", "verdadeiro", "oficial")
    else:
        prova_oficial = bool(prova_oficial)
    # S-286: banca por extenso ("Fundação Carlos Chagas") nao virava
    # oficial_fcc, so a sigla.
    _banca_norm = _sem_acento(banca_limpa)
    if fonte_norm == "oficial" and _banca_norm in ("fcc", "fundacao carlos chagas"):
        fonte_norm = "oficial_fcc"
    if not fonte_norm and prova_oficial:
        fonte_norm = "oficial_fcc" if _banca_norm in (
            "fcc", "fundacao carlos chagas") else "oficial"
    return {
        "banca": banca_limpa,
        "ano": ano_int,
        "orgao": limpar_texto(orgao, 160),
        "cargo": limpar_texto(cargo, 160),
        "nivel": normalizar_nivel(nivel),
        "fonte": fonte_norm,
        # S-408: fonte inedita/material manda sobre a marcacao
        "prova_oficial": fonte_norm in FONTES_OFICIAIS
        or (prova_oficial and fonte_norm in ("",) + FONTES_OFICIAIS),
    }


def tem_metadados(meta: dict) -> bool:
    return bool(meta.get("banca") or meta.get("ano") or meta.get("orgao")
                or meta.get("cargo") or meta.get("nivel") or meta.get("fonte"))


def aplicar_no_arquivo(record: SourceFile, meta: dict, *, so_vazios: bool = False) -> None:
    """Grava os metadados no registro do arquivo importado."""
    valores = {"banca": meta.get("banca", ""), "ano": meta.get("ano"),
               "orgao": meta.get("orgao", ""), "cargo": meta.get("cargo", ""),
               "nivel": meta.get("nivel", ""), "fonte": meta.get("fonte", "")}
    for campo, valor in valores.items():
        if valor in (None, ""):
            continue
        if so_vazios and getattr(record, campo, None) not in (None, ""):
            continue
        setattr(record, campo, valor)
    if meta.get("prova_oficial"):
        record.prova_oficial = True


def aplicar_na_questao(q: Question, meta: dict, *, so_vazios: bool = False) -> None:
    """Etiqueta uma questão. banca/ano vão para exam_board/year (já existiam)."""
    pares = [("exam_board", meta.get("banca", "")), ("year", meta.get("ano")),
             ("orgao", meta.get("orgao", "")), ("cargo", meta.get("cargo", "")),
             ("nivel", meta.get("nivel", "")), ("fonte", meta.get("fonte", ""))]
    for campo, valor in pares:
        if valor in (None, ""):
            continue
        # exam_board tem default "FCC": com so_vazios, "FCC" conta como vazio
        atual = getattr(q, campo, None)
        if so_vazios and atual not in (None, "") and not (campo == "exam_board" and atual == "FCC"):
            continue
        setattr(q, campo, valor)


def meta_do_arquivo(record: SourceFile) -> dict:
    """Metadados guardados no arquivo (para reprocessar sem perder etiqueta)."""
    return {"banca": getattr(record, "banca", "") or "", "ano": getattr(record, "ano", None),
            "orgao": getattr(record, "orgao", "") or "", "cargo": getattr(record, "cargo", "") or "",
            "nivel": getattr(record, "nivel", "") or "", "fonte": getattr(record, "fonte", "") or "",
            "prova_oficial": bool(getattr(record, "prova_oficial", False))}


def backfill(db: Session, owner: str) -> dict:
    """Etiqueta conservadora do que já existe. Só preenche vazio; idempotente."""
    arquivos = db.query(SourceFile).filter_by(owner_id=owner).all()
    seed_ids = [f.id for f in arquivos if f.original_name == SEED_NAME]
    lote_ids = [f.id for f in arquivos if LOTE_RE.match(f.original_name or "")]
    resultado = {"seed_etiquetadas": 0, "lote_etiquetadas": 0}

    def etiquetar(file_ids, nivel, fonte):
        if not file_ids:
            return 0
        qs = (db.query(Question)
              .filter(Question.owner_id == owner,
                      Question.source_file_id.in_(file_ids)).all())
        n = 0
        for q in qs:
            mudou = False
            if not (q.nivel or ""):
                q.nivel = nivel
                mudou = True
            if not (q.fonte or ""):
                q.fonte = fonte
                mudou = True
            n += 1 if mudou else 0
        return n

    resultado["seed_etiquetadas"] = etiquetar(seed_ids, "medio", "material_john")
    resultado["lote_etiquetadas"] = etiquetar(lote_ids, "medio", "inedita")
    # exam_board tem default "FCC": inédita/material herdava a banca e o
    # contador atribuía tudo à FCC. Limpa a banca de quem não é oficial
    # (só o default exato; banca real de outra fonte não é tocada aqui
    # porque fonte vazia não entra nesta regra).
    # S-286: default gravado como "fcc"/" FCC " nao era limpo (so o
    # exato "FCC"); caixa/espaco nao mudam a atribuicao errada.
    resultado["banca_limpa"] = (db.query(Question)
        .filter(Question.owner_id == owner,
                Question.fonte.in_(("inedita", "material_john")),
                func.lower(func.trim(func.coalesce(Question.exam_board, ""))) == "fcc")
        .update({Question.exam_board: ""}, synchronize_session=False))
    # o registro do arquivo acompanha (sem sobrescrever o que já foi informado)
    for f in arquivos:
        if f.id in seed_ids:
            aplicar_no_arquivo(f, {"nivel": "medio", "fonte": "material_john"}, so_vazios=True)
        elif f.id in lote_ids:
            aplicar_no_arquivo(f, {"nivel": "medio", "fonte": "inedita"}, so_vazios=True)
    db.commit()
    return resultado


# ------------------------------------------------------------------- filtros
# Dimensões filtráveis: nome público -> coluna da questão.
DIMENSOES = {
    "disciplina": Question.subject,
    "assunto": Question.topic,
    "banca": Question.exam_board,
    "ano": Question.year,
    "orgao": Question.orgao,
    "cargo": Question.cargo,
    "nivel": Question.nivel,
    "fonte": Question.fonte,
}
# assunto/órgão/cargo casam por trecho (ex.: orgao=TRT acha "TRT-13");
# os demais são exatos (sem diferenciar maiúsculas/acentos de caixa).
_POR_TRECHO = {"assunto", "orgao", "cargo"}


def normalizar_filtros(brutos: dict) -> dict:
    """Valida/normaliza filtros vindos da query string. ValueError se inválido."""
    filtros = {}
    for nome, valor in (brutos or {}).items():
        if valor is None or str(valor).strip() == "":
            continue
        if nome == "nivel":
            filtros[nome] = normalizar_nivel(str(valor))
        elif nome == "fonte":
            filtros[nome] = normalizar_fonte(str(valor))
        elif nome == "ano":
            # S-503: mesmo ano da importacao (S-286): 4 digitos
            # ASCII em 1900-2100. int() cru aceitava "2_023",
            # "+2023", "23", "-5" e gigante fora do bigint.
            texto_ano = str(valor).strip()
            if not re.fullmatch(r"[0-9]{4}", texto_ano) \
                    or not 1900 <= int(texto_ano) <= 2100:
                raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
            filtros[nome] = int(texto_ano)
        elif nome in DIMENSOES:
            filtros[nome] = limpar_texto(str(valor), 200)
        # nomes desconhecidos são ignorados (compatibilidade)
    return filtros


# Dimensões que só existem em prova oficial: banca/ano/órgão/cargo.
# Questão inédita ou do material NÃO é da FCC só porque exam_board tem
# default "FCC" — contar/filtrar essas dimensões sem exigir
# fonte='oficial_fcc' atribuía 2.085 questões à FCC quando as oficiais
# com ano somavam ~253. Com a restrição, contador e filtro batem.
_DIMENSOES_OFICIAIS = {"banca", "ano", "orgao", "cargo"}


_ACENTOS_POR_BASE = {
    "a": "áàâãÁÀÂÃ", "e": "éêÉÊ", "i": "íÍ", "o": "óôõÓÔÕ",
    "u": "úÚ", "c": "çÇ", "n": "ñÑ", "y": "ýÝ",
}


def _coluna_sem_acento(coluna, valor_norm: str):
    """S-291: coluna normalizada no SQL (sem acento/caixa, espacos
    colapsados) p/ filtro casar "sao paulo" com "São  Paulo" em
    SQLite e Postgres, sem unaccent. So troca os acentos das
    letras do valor buscado: cadeia inteira estoura o parser do
    SQLite (stack overflow com ~35 replace aninhados)."""
    expr = func.coalesce(coluna, "")
    for base in sorted(set(valor_norm) & set(_ACENTOS_POR_BASE)):
        for letra in _ACENTOS_POR_BASE[base]:
            expr = func.replace(expr, letra, base)
    expr = func.replace(func.replace(expr, "  ", " "), "  ", " ")
    return func.lower(func.trim(expr))


def _valor_sem_acento(valor) -> str:
    return " ".join(_sem_acento(str(valor)).split())


def aplicar_filtros(query, filtros: dict, ignorar: str | None = None):
    """Aplica os filtros numa query de Question (opcionalmente pulando uma
    dimensão — usado nas facetas, para a contagem de cada opção refletir os
    OUTROS filtros, não ela mesma)."""
    filtros = filtros or {}
    # banca/ano/órgão/cargo só valem para oficial FCC (ver acima). Se o
    # aluno também filtrou fonte=inédita, o resultado é vazio de verdade,
    # não uma atribuição errada à banca.
    if any(nome in filtros and nome != ignorar
           for nome in _DIMENSOES_OFICIAIS):
        query = query.filter(Question.fonte.in_(FONTES_OFICIAIS))
    for nome, valor in filtros.items():
        if nome == ignorar:
            continue
        coluna = DIMENSOES[nome]
        if nome == "fonte" and valor in FONTES_OFICIAIS:
            query = query.filter(Question.fonte.in_(FONTES_OFICIAIS)); continue
        if nome == "fonte" and valor in FONTES_MATERIAL:
            query = query.filter(Question.fonte.in_(FONTES_MATERIAL)); continue
        if nome == "ano":
            query = query.filter(coluna == valor)
        elif nome == "disciplina":
            # apelidos antigos ("Português") contam como a disciplina do
            # edital ("Língua Portuguesa") no filtro e no contador
            rotulos = [r.lower() for r in
                       curadoria.apelidos_da_disciplina(str(valor))]
            query = query.filter(
                func.lower(func.coalesce(coluna, "")).in_(rotulos))
        elif nome == "assunto" and curadoria.eh_sem_classificacao(str(valor)):
            # "A classificar" = sem tópico de verdade, incluindo tópico
            # gravado igual ao nome da disciplina pelo importador
            rotulos = [r.lower() for r in curadoria.rotulos_sem_topico()]
            query = query.filter(
                func.lower(func.coalesce(coluna, "")).in_(rotulos))
        elif nome in _POR_TRECHO:
            trecho = (_valor_sem_acento(valor).replace("\\", "\\\\")
                      .replace("%", "\\%").replace("_", "\\_"))
            query = query.filter(
                _coluna_sem_acento(coluna, trecho).like(f"%{trecho}%", escape="\\"))
        else:
            alvo = _valor_sem_acento(valor)
            query = query.filter(_coluna_sem_acento(coluna, alvo) == alvo)
    return query


def _sem_fora_do_edital(query, preset: str | None):
    if preset == "dpe-pb":
        query = query.filter(func.lower(func.coalesce(Question.subject, ""))
                             .notin_(["direito previdenciário",
                                      "direito previdenciario"]))
    return query


# Nomes que podem abrir o enunciado como prefixo explícito (S-008
# inclui Previdenciário fora do edital, só na leitura).
_NOMES_PREFIXO = {nome: nome for nome in curadoria.EDITAL}
_NOMES_PREFIXO["Direito Previdenciário"] = "Direito Previdenciário"
_NOMES_PREFIXO["Direito Previdenciario"] = "Direito Previdenciário"
_SEPARADORES_PREFIXO = (" - ", " \u2013 ", " \u2014 ")


def _efetiva_e_fora(subject, statement, cache: dict):
    """(disciplina efetiva canônica, fora do edital DPE) da questão.

    Mesma regra de curadoria.corrigir_disciplina: prefixo explícito
    "Nome - / – / — " manda sobre o subject; sem prefixo, vale o
    subject. S-017 degrau 1: o candidato é o trecho antes do
    primeiro separador (nome de disciplina não contém separador),
    conferido em dicionário — sem varrer os 13 nomes por linha — e
    canonicalização/fora-do-edital (norm() com unicodedata+regex)
    são cacheados por (subject, candidato) na chamada: subjects se
    repetem milhares de vezes e eram o custo da contagem."""
    st = (statement or "").lstrip()
    candidato = None
    posicoes = [st.find(sep) for sep in _SEPARADORES_PREFIXO]
    posicoes = [p for p in posicoes if p > 0]
    if posicoes:
        bruto = st[:min(posicoes)].strip()
        candidato = _NOMES_PREFIXO.get(bruto)
        # S-278: so o fora-do-edital casa em qualquer caixa/acento/
        # espacos ("direito previdenciario  - ..." vazava do preset
        # DPE-PB); nome do edital em minuscula segue prosa, nao
        # prefixo explicito (regra S-017).
        if candidato is None and curadoria.norm(bruto) == "direito previdenciario":
            candidato = "Direito Previdenciário"
    chave = (subject, candidato)
    if chave not in cache:
        canonica = curadoria.disciplina_canonica(candidato or subject)
        cache[chave] = (canonica, curadoria.fora_do_edital_dpe(canonica))
    return cache[chave]


def _prefixo_enunciado():
    """Só o começo do enunciado, cortado no SQL: a disciplina efetiva
    depende apenas do prefixo explícito ("Nome - ...", nome mais longo
    do edital tem 45 letras + separador de 3 = 48). Trazer o statement
    inteiro de todo o acervo a cada faceta era o peso da contagem
    (S-004). ltrim com o conjunto de espaços do strip() mantém o
    comportamento da leitura com espaços/tab à esquerda."""
    return func.substr(
        func.ltrim(func.coalesce(Question.statement, ""),
                   " \t\n\r\x0b\x0c"),
        1, 48)


def _itens_contagem(cont: dict) -> list[dict]:
    itens = [{"valor": v, "questoes": n} for v, n in cont.items()]
    # opções com questões primeiro (mais numerosas), vazias por último
    itens.sort(key=lambda i: (i["valor"] == "", -i["questoes"], str(i["valor"])))
    return itens


def _donos(owner) -> list:
    return list(owner) if isinstance(owner, (list, tuple)) else [owner]


def _flag_nao_afirmativa(coluna):
    # S-715: flag legada em texto ("true"/" sim ") nao casa
    # isnot(True) no SQL e curadoria/arquivada entrava no
    # total/ids/contagens das facetas; pelo CAST, so afirmativa
    # explicita exclui (padrao S-641).
    return func.coalesce(
        func.lower(func.trim(cast(coluna, String))), ""
    ).notin_(("true", "1", "sim"))


def _contagens_disciplina(db: Session, owner, filtros: dict,
                          preset: str | None = None) -> list[dict]:
    # Contagem por disciplina efetiva, refletindo os OUTROS filtros:
    # agrupar pelo subject gravado fazia o contador divergir da lista
    # filtrada (Constitucional 264 no contador x 293 na lista).
    # S-343: com pessoal+base, a mesma questao (enunciado normalizado)
    # conta uma vez, igual sessao/status; dono unico mantem o prefixo
    # leve do S-004 (sem enunciado inteiro).
    multi = len(_donos(owner)) > 1
    enunciado = Question.statement if multi else _prefixo_enunciado()
    q = (db.query(Question.subject, enunciado)
         .filter(Question.owner_id.in_(_donos(owner)),
                 _flag_nao_afirmativa(Question.needs_review),
                 _flag_nao_afirmativa(Question.arquivada)))
    q = aplicar_filtros(q, filtros, ignorar="disciplina")
    cont: dict[str, int] = {}
    cache: dict = {}
    vistos: set[str] = set()
    for subject, statement in q.order_by(Question.id).all():
        chave, fora = _efetiva_e_fora(subject, statement, cache)
        if preset == "dpe-pb" and fora:
            continue
        if multi:
            chave_dup = curadoria.norm(statement)
            if chave_dup and chave_dup in vistos:
                continue
            vistos.add(chave_dup)
        cont[chave] = cont.get(chave, 0) + 1
    return _itens_contagem(cont)


def _contagens(db: Session, owner: str, filtros: dict, dimensao: str,
               sempre: tuple = (), preset: str | None = None,
               ids_disciplina: list | None = None) -> list[dict]:
    if dimensao == "disciplina":
        return _contagens_disciplina(db, owner, filtros, preset=preset)
    coluna = DIMENSOES[dimensao]
    # S-343: pessoal+base deduplica por enunciado nesta dimensao
    # (apos os filtros dela, igual a sessao); dono unico segue no
    # group_by leve.
    multi = len(_donos(owner)) > 1
    if multi:
        q = (db.query(coluna, Question.id, Question.statement)
             .filter(Question.owner_id.in_(_donos(owner)),
                     _flag_nao_afirmativa(Question.needs_review),
                     _flag_nao_afirmativa(Question.arquivada)))
    else:
        q = (db.query(coluna, func.count(Question.id))
             .filter(Question.owner_id.in_(_donos(owner)),
                     _flag_nao_afirmativa(Question.needs_review),
                     _flag_nao_afirmativa(Question.arquivada)))
    if dimensao in _DIMENSOES_OFICIAIS:
        # contador de banca/ano/órgão/cargo só soma oficial FCC
        q = q.filter(Question.fonte.in_(FONTES_OFICIAIS))
    if ids_disciplina is not None:
        # S-006: filtro de disciplina vale pela EFETIVA (prefixo), igual
        # à lista/total — filtrar pelo subject gravado fazia assunto/
        # fonte/ano/banca somarem menos que o total do filtro. Os ids
        # já vêm com o preset aplicado pela efetiva, então o corte
        # fora-do-edital pelo subject não entra de novo aqui.
        q = q.filter(Question.id.in_(ids_disciplina))
        _sem_disc = {k: v for k, v in (filtros or {}).items()
                     if k != "disciplina"}
        q = aplicar_filtros(q, _sem_disc, ignorar=dimensao)
    else:
        q = _sem_fora_do_edital(
            aplicar_filtros(q, filtros, ignorar=dimensao), preset)
    if multi:
        linhas_dict: dict = {}
        vistos: set[str] = set()
        for valor, _qid, statement in q.order_by(Question.id).all():
            chave_dup = curadoria.norm(statement)
            if chave_dup and chave_dup in vistos:
                continue
            vistos.add(chave_dup)
            linhas_dict[valor] = linhas_dict.get(valor, 0) + 1
        linhas = list(linhas_dict.items())
    else:
        linhas = q.group_by(coluna).all()
    cont = {}
    rotulos: dict = {}
    for valor, n in linhas:
        chave = "" if valor is None else valor
        if dimensao == "disciplina":
            chave = curadoria.disciplina_canonica(str(chave))
        elif dimensao == "assunto":
            # sem o subject aqui, tópico igual a nome de disciplina
            # também é "sem tópico" (ver curadoria.topico_canonico)
            chave = curadoria.topico_canonico("", str(chave))
        if dimensao == "ano":
            cont[chave] = cont.get(chave, 0) + n
            continue
        # S-291: "São Paulo"/"Sao Paulo"/"são  paulo" e "FCC"/"fcc"
        # sao o mesmo valor da faceta; rotulo = grafia mais comum.
        chave_norm = _valor_sem_acento(chave)
        cont[chave_norm] = cont.get(chave_norm, 0) + n
        if chave_norm not in rotulos or n > rotulos[chave_norm][1]:
            rotulos[chave_norm] = (" ".join(str(chave).split()), n)
    if dimensao != "ano":
        cont = {rotulos[k][0]: n for k, n in cont.items()}
    for valor in sempre:
        if not any(_valor_sem_acento(k) == _valor_sem_acento(valor)
                   for k in cont):
            cont.setdefault(valor, 0)
    itens = [{"valor": v, "questoes": n} for v, n in cont.items()]
    # opções com questões primeiro (mais numerosas), vazias por último
    itens.sort(key=lambda i: (i["valor"] == "", -i["questoes"], str(i["valor"])))
    return itens


def facetas(db: Session, owner: str, filtros: dict, preset: str | None = None) -> dict:
    """Contagens por filtro + total e ids do filtro atual (para a UI mostrar
    quantas questões a sessão terá antes de começar, inclusive cruzando com
    só-erros/só-não-respondidas no cliente)."""
    # S-343: pessoal+base deduplica por enunciado normalizado (1a
    # copia por id, igual sessao); dono unico mantem prefixo leve.
    multi = len(_donos(owner)) > 1
    enunciado = Question.statement if multi else _prefixo_enunciado()
    base = (db.query(Question.id, Question.subject, enunciado)
            .filter(Question.owner_id.in_(_donos(owner)),
                    _flag_nao_afirmativa(Question.needs_review),
                    _flag_nao_afirmativa(Question.arquivada)))
    # disciplina filtra pela efetiva (prefixo), fora do SQL, igual à lista
    _sem_disc = {k: v for k, v in (filtros or {}).items() if k != "disciplina"}
    _alvo = curadoria.disciplina_canonica(str(filtros["disciplina"])) if (filtros or {}).get("disciplina") else ""
    ids = []
    cont_disc: dict[str, int] = {}
    _cache: dict = {}
    _vistos_cont: set[str] = set()
    _vistos_ids: set[str] = set()
    for _i, _subj, _st in aplicar_filtros(base, _sem_disc).order_by(Question.id).all():
        _efetiva, _fora = _efetiva_e_fora(_subj, _st, _cache)
        if preset == "dpe-pb" and _fora:
            continue
        _chave_dup = curadoria.norm(_st) if multi else ""
        # contagem por disciplina reflete os OUTROS filtros (sem ela)
        if not (_chave_dup and _chave_dup in _vistos_cont):
            _vistos_cont.add(_chave_dup)
            cont_disc[_efetiva] = cont_disc.get(_efetiva, 0) + 1
        if _alvo and _efetiva != _alvo:
            continue
        if _chave_dup and _chave_dup in _vistos_ids:
            continue
        _vistos_ids.add(_chave_dup)
        ids.append(_i)
    # S-006: ids da disciplina efetiva p/ as contagens das outras
    # dimensões. Sem outro filtro, são os próprios ids; com outro
    # filtro, precisa do conjunto sem ele (cada dimensão ignora a si
    # mesma), então uma varredura leve extra só nesse caso.
    # S-008: sem filtro de disciplina, o corte fora-do-edital do
    # preset tambem vale pela efetiva nas outras dimensoes (antes so
    # pelo subject gravado: questao no total sumia de assunto/fonte).
    ids_disciplina = None
    if (_alvo or preset == "dpe-pb") and not _sem_disc:
        ids_disciplina = ids
    elif _alvo or preset == "dpe-pb":
        ids_disciplina = []
        for _i, _subj, _st in base.order_by(Question.id).all():
            _efetiva, _fora = _efetiva_e_fora(_subj, _st, _cache)
            if _alvo and _efetiva != _alvo:
                continue
            if preset == "dpe-pb" and _fora:
                continue
            ids_disciplina.append(_i)
    fontes = _contagens(db, owner, filtros, "fonte", sempre=FONTES,
                        preset=preset, ids_disciplina=ids_disciplina)
    anos = _contagens(db, owner, filtros, "ano", preset=preset,
                      ids_disciplina=ids_disciplina)
    por_fonte = {str(i["valor"]): i["questoes"] for i in fontes}
    oficiais = por_fonte.get("oficial_fcc", 0) + por_fonte.get("oficial", 0)
    oficiais_com_ano = sum(i["questoes"] for i in anos
                           if str(i["valor"]) not in ("", "None"))
    # S-173 (L9): corte de assuntos avisado (campos aditivos), nao
    # silencioso — quem consome sabe quantos ficaram fora da lista
    assuntos = _contagens(db, owner, filtros, "assunto", preset=preset,
                          ids_disciplina=ids_disciplina)
    return {
        "total": len(ids),
        "ids": ids,
        "filtros": filtros,
        # Contadores por fonte, explícitos e somando o total dos outros
        # filtros: oficial FCC é SÓ oficial; inédita/material nunca
        # entram em banca/ano/órgão.
        "por_fonte": {
            "oficial_fcc": oficiais,
            "inedita": por_fonte.get("inedita", 0),
            "material_john": por_fonte.get("material_john", 0) + por_fonte.get("material", 0),
            # S-173 (L9): fonte legada/desconhecida conta em sem_fonte,
            # senao por_fonte nao soma o total e a questao some da conta
            "sem_fonte": sum(n for v, n in por_fonte.items()
                             if v not in FONTES),
        },
        "oficiais_fcc": oficiais,
        "oficiais_sem_ano": max(0, oficiais - oficiais_com_ano),
        "disciplinas": _itens_contagem(cont_disc),
        "assuntos": assuntos[:500],
        "assuntos_total": len(assuntos),
        "assuntos_truncados": max(0, len(assuntos) - 500),
        "bancas": _contagens(db, owner, filtros, "banca", preset=preset,
                           ids_disciplina=ids_disciplina),
        "anos": anos,
        "orgaos": _contagens(db, owner, filtros, "orgao", preset=preset,
                           ids_disciplina=ids_disciplina),
        "cargos": _contagens(db, owner, filtros, "cargo", preset=preset,
                           ids_disciplina=ids_disciplina),
        "niveis": _contagens(db, owner, filtros, "nivel", sempre=NIVEIS,
                           preset=preset, ids_disciplina=ids_disciplina),
        "fontes": fontes,
    }
