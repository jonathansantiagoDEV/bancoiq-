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

from sqlalchemy import inspect, text, func
from sqlalchemy.orm import Session

from ..models import Question, SourceFile

NIVEIS = ("medio", "superior")
FONTES = ("oficial_fcc", "inedita", "material_john")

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
    return "".join(c for c in unicodedata.normalize("NFKD", valor or "")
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
        "oficial_fcc": "oficial_fcc", "oficial": "oficial_fcc",
        "prova_oficial": "oficial_fcc", "fcc_oficial": "oficial_fcc",
        "inedita": "inedita", "ineditas": "inedita", "simulado": "inedita",
        "material_john": "material_john", "material": "material_john",
        "meu_material": "material_john",
    }
    if v in apelidos:
        return apelidos[v]
    raise ValueError("Fonte inválida: use oficial_fcc, inedita ou material_john.")


def limpar_texto(valor: str | None, limite: int) -> str:
    return " ".join((valor or "").split())[:limite]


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
        try:
            ano_int = int(str(ano).strip())
        except (TypeError, ValueError):
            raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
        if not 1900 <= ano_int <= 2100:
            raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
    fonte_norm = normalizar_fonte(fonte)
    if not fonte_norm and prova_oficial and banca_limpa.upper() in ("", "FCC"):
        fonte_norm = "oficial_fcc"
    return {
        "banca": banca_limpa,
        "ano": ano_int,
        "orgao": limpar_texto(orgao, 160),
        "cargo": limpar_texto(cargo, 160),
        "nivel": normalizar_nivel(nivel),
        "fonte": fonte_norm,
        "prova_oficial": bool(prova_oficial) or fonte_norm == "oficial_fcc",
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
            try:
                filtros[nome] = int(str(valor).strip())
            except ValueError:
                raise ValueError("Ano inválido: informe um ano com 4 dígitos, ex.: 2023.")
        elif nome in DIMENSOES:
            filtros[nome] = limpar_texto(str(valor), 200)
        # nomes desconhecidos são ignorados (compatibilidade)
    return filtros


def aplicar_filtros(query, filtros: dict, ignorar: str | None = None):
    """Aplica os filtros numa query de Question (opcionalmente pulando uma
    dimensão — usado nas facetas, para a contagem de cada opção refletir os
    OUTROS filtros, não ela mesma)."""
    for nome, valor in (filtros or {}).items():
        if nome == ignorar:
            continue
        coluna = DIMENSOES[nome]
        if nome == "ano":
            query = query.filter(coluna == valor)
        elif nome in _POR_TRECHO:
            trecho = str(valor).lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.filter(func.lower(coluna).like(f"%{trecho}%", escape="\\"))
        else:
            query = query.filter(func.lower(func.coalesce(coluna, "")) == str(valor).lower())
    return query


def _contagens(db: Session, owner: str, filtros: dict, dimensao: str,
               sempre: tuple = ()) -> list[dict]:
    coluna = DIMENSOES[dimensao]
    q = (db.query(coluna, func.count(Question.id))
         .filter(Question.owner_id.in_(owner if isinstance(owner, (list, tuple)) else [owner]), Question.needs_review.isnot(True)))
    q = aplicar_filtros(q, filtros, ignorar=dimensao)
    linhas = q.group_by(coluna).all()
    cont = {}
    for valor, n in linhas:
        chave = "" if valor is None else valor
        cont[chave] = cont.get(chave, 0) + n
    for valor in sempre:
        cont.setdefault(valor, 0)
    itens = [{"valor": v, "questoes": n} for v, n in cont.items()]
    # opções com questões primeiro (mais numerosas), vazias por último
    itens.sort(key=lambda i: (i["valor"] == "", -i["questoes"], str(i["valor"])))
    return itens


def facetas(db: Session, owner: str, filtros: dict) -> dict:
    """Contagens por filtro + total e ids do filtro atual (para a UI mostrar
    quantas questões a sessão terá antes de começar, inclusive cruzando com
    só-erros/só-não-respondidas no cliente)."""
    base = (db.query(Question.id)
            .filter(Question.owner_id.in_(owner if isinstance(owner, (list, tuple)) else [owner]), Question.needs_review.isnot(True)))
    ids = [i for (i,) in aplicar_filtros(base, filtros).order_by(Question.id).all()]
    return {
        "total": len(ids),
        "ids": ids,
        "filtros": filtros,
        "disciplinas": _contagens(db, owner, filtros, "disciplina"),
        "assuntos": _contagens(db, owner, filtros, "assunto")[:500],
        "bancas": _contagens(db, owner, filtros, "banca"),
        "anos": _contagens(db, owner, filtros, "ano"),
        "orgaos": _contagens(db, owner, filtros, "orgao"),
        "cargos": _contagens(db, owner, filtros, "cargo"),
        "niveis": _contagens(db, owner, filtros, "nivel", sempre=NIVEIS),
        "fontes": _contagens(db, owner, filtros, "fonte", sempre=FONTES),
    }
