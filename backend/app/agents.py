"""API de agentes spider x mengão (v17.16f, desenho aprovado por John 2026-12-19;
correções da auditoria do mengão 18:10: lease 10 min, claim/lease conferidos
em responses, status conferido em audit, enums fechados, schema_version/
request_id, teto de tentativas com blocked/dead-letter e rate limit por IP).

Tabelas novas e isoladas (só CREATE TABLE IF NOT EXISTS via create_all);
nenhuma tabela existente é alterada e nada é apagado. Chave de agente só
existe como hash com sal no banco; o valor em claro vive apenas na variável
de ambiente do Render (AGENT_KEY_SPIDER / AGENT_KEY_MENGAO), configurada
manualmente por John. Sem essas variáveis, a API responde 401 para todos.
"""
import hashlib
import hmac
import os
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import (DateTime, Integer, String, Text, UniqueConstraint,
                        case, func, inspect, or_, text, update)
from sqlalchemy.orm import Mapped, Session, mapped_column

from .database import Base, engine, get_db

LEASE_MIN = 10
MAX_BODY = 64 * 1024
RATE_PER_MIN = 60
RATE_IP_PER_MIN = 120
MAX_ATTEMPTS = 3
SCHEMA_VERSION = 1
_HISTORICO_MAX = 200  # S-160 (L8)
TYPE_ENUM = {"correction", "audit", "bug", "feature", "question", "info"}
PRIORITY_ENUM = {"low", "normal", "high", "urgent"}

ESCOPOS = {
    "spider": "tasks:read tasks:claim tasks:respond",
    "mengao": "tasks:create tasks:read tasks:audit",
}

# S-144: id de caminho com faixa (padrao S-137 do main.py): inteiro
# acima do bigint ia direto a query e estourava no Postgres (500)
# em vez do 404 amigavel. Gigante recusa 422 antes do handler.
_IdPath = Annotated[int, Path(ge=1, le=9223372036854775807)]


def _texto(valor) -> str:
    # S-212: campo nao-texto vale vazio; str() gravava o repr
    # "['...']"/"{...}" como chave/titulo/corpo da tarefa.
    return valor if isinstance(valor, str) else ""


def _inteiro_legado(valor) -> int:
    """S-509: attempts/schema_version gravados como texto legado
    ("2"/"lixo", coluna antiga sem tipo forte) estouravam as
    comparacoes cruas (>= MAX_ATTEMPTS) com TypeError e derrubavam
    toda rota /agents. Texto numerico vale como numero; lixo, bool
    e negativo valem 0 (nenhuma tentativa provavel), sem apagar a
    tarefa."""
    if isinstance(valor, bool):
        return 0
    if isinstance(valor, int):
        return max(0, valor)
    if isinstance(valor, float):
        return max(0, int(valor)) if valor == valor and abs(valor) != float("inf") else 0
    if isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        if digitos.isascii() and digitos.isdigit() and len(digitos) <= 18:
            return max(0, int(texto))
    return 0


def _status_legado(valor) -> str:
    """S-605: status gravado com caixa/espaco (" Pending ")
    normaliza, igual ao simulado (S-580); nao-texto vale vazio.
    Sem isto a tarefa sumia da lista, claim dava 409 eterno e
    lease vencido nunca expirava. S-283 so normalizou a consulta."""
    return valor.strip().lower() if isinstance(valor, str) else ""


def _status_e(status: str):
    """Filtro SQL do status normalizado (caixa/espaco das pontas)."""
    return func.lower(func.trim(AgentTask.status)) == status


def _sem_tz(valor: datetime | None) -> datetime | None:
    # S-448: Postgres timestamptz volta aware; o relogio interno e
    # naive UTC (classe S-387/S-428/S-431).
    if valor is not None and valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # S-628: aware no extremo do calendario estoura a
            # conversao p/ UTC; vale o limite (max/min), igual ao
            # S-568 nos servicos, nunca 500 no responder.
            return (datetime.max if valor.utcoffset() < timedelta(0)
                    else datetime.min)
    return valor


class AgentKey(Base):
    __tablename__ = "agent_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    salt: Mapped[str] = mapped_column(String(64))
    key_hash: Mapped[str] = mapped_column(String(128), index=True)
    scopes: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AgentTask(Base):
    __tablename__ = "agent_tasks"
    __table_args__ = (UniqueConstraint("sender", "idempotency_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sender: Mapped[str] = mapped_column(String(40), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(40), default="correction")
    title: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), default="normal")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    claimed_by: Mapped[str] = mapped_column(String(40), default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    request_id: Mapped[str] = mapped_column(String(64), default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentResponse(Base):
    __tablename__ = "agent_responses"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    author: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(30))  # entrega|auditoria|expiracao
    body: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentAudit(Base):
    __tablename__ = "agent_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    operation: Mapped[str] = mapped_column(String(60))
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[str] = mapped_column(String(40))
    ip: Mapped[str] = mapped_column(String(60), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def _hash(salt: str, key: str) -> str:
    return hashlib.sha256(f"{salt}:{key}".encode()).hexdigest()


_tabelas_ok = False


def _garantir(db: Session):
    """Cria tabelas novas (aditivo) e registra hashes das chaves do ambiente."""
    global _tabelas_ok
    if not _tabelas_ok:
        Base.metadata.create_all(bind=engine, tables=[
            AgentKey.__table__, AgentTask.__table__,
            AgentResponse.__table__, AgentAudit.__table__])
        # Migração só aditiva (v17.16f): colunas novas em agent_tasks se a
        # tabela já existia da v17.16e. Nada é apagado nem alterado de tipo.
        colunas = {c["name"] for c in inspect(engine).get_columns("agent_tasks")}
        novas = {"attempts": "INTEGER DEFAULT 0",
                 "schema_version": "INTEGER DEFAULT 1",
                 "request_id": "VARCHAR(64) DEFAULT ''"}
        faltantes = {k: v for k, v in novas.items() if k not in colunas}
        if faltantes:
            with engine.begin() as conn:
                for nome, tipo in faltantes.items():
                    conn.execute(text(
                        f"ALTER TABLE agent_tasks ADD COLUMN {nome} {tipo}"))
        _tabelas_ok = True
    for agent, env in (("spider", "AGENT_KEY_SPIDER"), ("mengao", "AGENT_KEY_MENGAO")):
        valor = os.environ.get(env, "").strip()
        existentes = db.query(AgentKey).filter(AgentKey.agent == agent).all()
        # S-251: a chave do ambiente e a UNICA ativa do agente.
        # Rotacionar a variavel revoga a antiga (chave vazada nao
        # segue valida) e remover a variavel desliga o agente, como
        # a docstring promete. Revogacao manual da propria chave do
        # ambiente e respeitada (nao ressuscita).
        atual = None
        if valor:
            # S-475: linha legada com key_hash/salt NULL estourava
            # o compare_digest (TypeError) e derrubava toda rota
            # /agents; sem hash/salt texto nao e a chave do ambiente.
            atual = next((k for k in existentes
                          if isinstance(k.key_hash, str)
                          and isinstance(k.salt, str)
                          and hmac.compare_digest(k.key_hash, _hash(k.salt, valor))),
                         None)
            if atual is None:
                salt = secrets.token_hex(16)
                atual = AgentKey(agent=agent, salt=salt,
                                 key_hash=_hash(salt, valor),
                                 scopes=ESCOPOS[agent])
                db.add(atual)
                existentes.append(atual)
            elif atual.revoked_at is None:
                atual.scopes = ESCOPOS[agent]  # escopo acompanha o codigo
        mudou = False
        for k in existentes:
            if k is not atual and k.revoked_at is None:
                k.revoked_at = datetime.utcnow()
                mudou = True
        if mudou or valor:
            db.commit()


_hits: dict[int, deque] = defaultdict(deque)
_hits_ip: dict[str, deque] = defaultdict(deque)
# S-038: teto de CHAVES de _hits_ip. A cobranca e antes da
# autenticacao e a fila so e limpa quando o mesmo IP volta:
# enxurrada de IPs distintos sem chave deixava uma entrada por IP
# guardada para sempre (mesma classe do S-034/S-035).
_HITS_IP_MAX_CHAVES = 10000


def _limitar_chaves_hits_ip() -> None:
    """Mantem _hits_ip com no maximo _HITS_IP_MAX_CHAVES chaves:
    primeiro purga as vencidas/vazias; se ainda passar, sai a mais
    antiga que NAO esta no teto (balde cheio esta limitando alguem
    e e preservado; so sai se nao houver outra). Evacua em lote
    ate 90% do teto para nao varrer o dict a cada insercao."""
    if len(_hits_ip) <= _HITS_IP_MAX_CHAVES:
        return
    agora = time.time()
    for chave in list(_hits_ip):
        fila = _hits_ip[chave]
        while fila and fila[0] < agora - 60:
            fila.popleft()
        if not fila:
            del _hits_ip[chave]
    if len(_hits_ip) <= _HITS_IP_MAX_CHAVES:
        return
    alvo = int(_HITS_IP_MAX_CHAVES * 0.9)
    ordenadas = sorted(
        _hits_ip,
        key=lambda c: (len(_hits_ip[c]) >= RATE_IP_PER_MIN,
                       _hits_ip[c][-1] if _hits_ip[c] else 0.0))
    for chave in ordenadas[:len(_hits_ip) - alvo]:
        del _hits_ip[chave]


def _ip_real(request: Request) -> str:
    # S-021, mesmo critério do login (P1.6): atrás do proxy do Render,
    # o IP real é o ÚLTIMO do X-Forwarded-For (acrescentado pelo
    # proxy); o começo da cadeia pode ser forjado pelo cliente. Só
    # request.client.host era o IP do proxy: um balde único para todo
    # mundo, que spam sem chave podia esgotar travando os agentes.
    # S-143: so a cauda importa (ultimo item, do proxy); cadeia
    # forjada gigante nao e dividida inteira.
    partes = [p.strip() for p in
              request.headers.get("x-forwarded-for", "")[-512:].split(",")
              if p.strip()]
    if partes:
        return partes[-1][:60]
    return request.client.host if request.client else ""


def _rate_ip(request: Request):
    ip = _ip_real(request)
    agora = time.time()
    fila = _hits_ip[ip]
    while fila and fila[0] < agora - 60:
        fila.popleft()
    if len(fila) >= RATE_IP_PER_MIN:
        _limitar_chaves_hits_ip()
        raise HTTPException(429, "rate limit")
    fila.append(agora)
    _limitar_chaves_hits_ip()


def _auth(request: Request, db: Session, x_agent_key: str | None) -> AgentKey:
    _rate_ip(request)  # limita também tentativa sem chave / chave errada
    _garantir(db)
    if not x_agent_key:
        raise HTTPException(401, "unauthorized")
    for k in db.query(AgentKey).filter(AgentKey.revoked_at.is_(None)).all():
        # S-475: idem _garantir — NULL legado pula, nao derruba.
        if (isinstance(k.key_hash, str) and isinstance(k.salt, str)
                and hmac.compare_digest(k.key_hash, _hash(k.salt, x_agent_key))):
            agora = time.time()
            fila = _hits[k.id]
            while fila and fila[0] < agora - 60:
                fila.popleft()
            if len(fila) >= RATE_PER_MIN:
                raise HTTPException(429, "rate limit")
            fila.append(agora)
            return k
    raise HTTPException(401, "unauthorized")


def _exigir(k: AgentKey, escopo: str):
    if escopo not in (k.scopes or "").split():
        raise HTTPException(403, "forbidden")


def _audit(db, k, op, task_id, result, request):
    ip = _ip_real(request)
    db.add(AgentAudit(agent=k.agent, operation=op, task_id=task_id,
                      result=result, ip=ip[:60]))


def _expirar(db: Session):
    agora = datetime.utcnow()
    # S-265: claimed com lease NULL tambem e vencido (sem lease nao ha
    # dono vivo provavel); filtrar IS NOT NULL deixava preso p/ sempre.
    vencidas = (db.query(AgentTask)
                .filter(_status_e("claimed"),  # S-605
                        or_(AgentTask.lease_expires_at.is_(None),
                            AgentTask.lease_expires_at < agora)).all())
    for t in vencidas:
        esgotou = _inteiro_legado(t.attempts) >= MAX_ATTEMPTS  # S-509
        t.status = "blocked" if esgotou else "pending"
        t.claimed_by = ""
        t.lease_expires_at = None
        db.add(AgentResponse(
            task_id=t.id, author="system", kind="expiracao",
            body=(f"Lease de {LEASE_MIN} min vencido sem resposta "
                  f"(tentativa {_inteiro_legado(t.attempts)}/{MAX_ATTEMPTS}); "
                  + ("teto atingido, tarefa blocked/dead-letter."
                     if esgotou else "tarefa voltou a pending."))))
    if vencidas:
        db.commit()


async def _payload(request: Request) -> dict:
    bruto = await request.body()
    if len(bruto) > MAX_BODY:
        raise HTTPException(413, "payload too large")
    try:
        dados = await request.json() if bruto else {}
    except Exception:
        raise HTTPException(422, "invalid json")
    # S-332: payload nao-dict (lista/texto/numero) virava {} e
    # responder concluida a tarefa done com corpo vazio.
    if not isinstance(dados, dict):
        raise HTTPException(422, "payload must be a JSON object")
    # S-486: surrogate solto ("\\ud800") nao e UTF-8 valido; gravado
    # no titulo/corpo derrubava o commit com 500. Recusa na leitura.
    pilha = [dados]
    while pilha:
        no = pilha.pop()
        if isinstance(no, str):
            try:
                no.encode("utf-8")
            except UnicodeEncodeError:
                raise HTTPException(422, "invalid text encoding")
        elif isinstance(no, dict):
            pilha.extend(no.keys())
            pilha.extend(no.values())
        elif isinstance(no, list):
            pilha.extend(no)
    return dados


def _task_out(t: AgentTask) -> dict:
    # S-581: texto legado fora de tipo (BLOB/NULL) vale vazio so
    # naquele campo; cru derrubava o JSON de listar/detalhe.
    # S-618: identidade/enum gravado com caixa/espaco normaliza
    # igual ao status (S-605); titulo/corpo/chave seguem exatos.
    return {"id": t.id, "sender": _status_legado(t.sender),
            "idempotency_key": _texto(t.idempotency_key),
            "type": _status_legado(t.type), "title": _texto(t.title),
            "body": _texto(t.body),
            "priority": _status_legado(t.priority), "status": _status_legado(t.status),  # S-605
            "claimed_by": _status_legado(t.claimed_by),
            "attempts": _inteiro_legado(t.attempts),  # S-509
            "schema_version": _inteiro_legado(t.schema_version) or SCHEMA_VERSION,
            "request_id": _texto(t.request_id),
            "lease_expires_at": t.lease_expires_at.isoformat() if t.lease_expires_at else None,
            "created_at": t.created_at.isoformat() if t.created_at else None}


router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/health")
def health(request: Request, db: Session = Depends(get_db),
           x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    return {"ok": True, "agent": k.agent, "api": "agents-v1",
            # S-160 (L8): versao nao e mais hardcoded defasada
            "version": os.environ.get("BANCOIQ_VERSION") or "agents-v1",
            "schema_version": SCHEMA_VERSION}


@router.post("/tasks")
async def criar(request: Request, db: Session = Depends(get_db),
                x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:create")
    dados = await _payload(request)
    idem = _texto(dados.get("idempotency_key")).strip()
    if not idem:
        raise HTTPException(422, "idempotency_key required")
    # S-266: truncar em silencio fazia chaves que so diferem depois do
    # 120o caractere colidirem (a segunda recebia 200 com a primeira).
    if len(idem) > 120:
        raise HTTPException(422, "idempotency_key too long (max 120)")
    # S-314: forma normalizada que a criacao grava (strip/caixa dos
    # enums S-283, defaults correction/normal, nao-texto vale vazio
    # S-212; titulo/corpo sem strip). Calculada antes da checagem de
    # idempotencia para comparar o retry na mesma forma, sem 409
    # falso por caixa/espaco de enum nem por default explicito. A
    # validacao dos enums segue depois da checagem: retry identico
    # nao vira 422.
    tipo = (_texto(dados.get("type")).strip().lower() or "correction")
    prioridade = (_texto(dados.get("priority")).strip().lower() or "normal")
    titulo = _texto(dados.get("title"))
    corpo = _texto(dados.get("body"))
    # S-618: sender gravado com caixa/espaco (" Mengao ") nao
    # casava o filtro cru e o retry duplicava a tarefa.
    existente = (db.query(AgentTask)
                 .filter(func.lower(func.trim(AgentTask.sender)) == k.agent,
                         AgentTask.idempotency_key == idem).first())
    if existente:
        # S-314: mesma chave com payload diferente devolvia a tarefa
        # antiga com 200 em silencio e a nova nunca nascia. Divergiu
        # em type/title/body/priority -> 409; igual -> 200 idempotente.
        # S-618: type/priority gravados com caixa/espaco comparam
        # normalizados, sem 409 falso no retry identico.
        divergentes = [campo for campo, recebido, gravado in (
            ("type", tipo, _status_legado(existente.type) or "correction"),
            ("title", titulo, existente.title or ""),
            ("body", corpo, existente.body or ""),
            ("priority", prioridade,
             _status_legado(existente.priority) or "normal"))
            if recebido != gravado]
        if divergentes:
            _audit(db, k, "tasks:create", existente.id, "conflict", request)
            db.commit()
            raise HTTPException(
                409, "idempotency_key already used with different payload ("
                + ", ".join(divergentes) + ")")
        _audit(db, k, "tasks:create", existente.id, "duplicate", request)
        db.commit()
        return JSONResponse(_task_out(existente), status_code=200)
    if tipo not in TYPE_ENUM:
        raise HTTPException(422, "type must be one of " + "|".join(sorted(TYPE_ENUM)))
    if prioridade not in PRIORITY_ENUM:
        raise HTTPException(422, "priority must be one of " + "|".join(sorted(PRIORITY_ENUM)))
    bruto_schema = dados.get("schema_version")
    if bruto_schema is None or bruto_schema == "":
        schema_v = SCHEMA_VERSION
    elif isinstance(bruto_schema, bool) or isinstance(bruto_schema, float):
        raise HTTPException(422, "schema_version invalid")
    else:
        try:
            schema_v = int(bruto_schema)
        except (TypeError, ValueError):
            raise HTTPException(422, "schema_version invalid")
    if schema_v != SCHEMA_VERSION:
        raise HTTPException(422, f"schema_version must be {SCHEMA_VERSION}")
    if len(titulo) > 300:
        raise HTTPException(422, "title too long (max 300)")
    # S-413: truncar request_id em silencio colidia ids que so
    # diferem depois do 64o caractere (mesma classe do S-266)
    if len(_texto(dados.get("request_id"))) > 64:
        raise HTTPException(422, "request_id too long (max 64)")
    request_id = _texto(dados.get("request_id")) or uuid.uuid4().hex
    t = AgentTask(sender=k.agent, idempotency_key=idem, type=tipo,
                  title=titulo, body=corpo,
                  priority=prioridade, schema_version=schema_v,
                  request_id=request_id)
    db.add(t)
    db.flush()
    _audit(db, k, "tasks:create", t.id, "created", request)
    db.commit()
    db.refresh(t)
    return JSONResponse(_task_out(t), status_code=201)


@router.get("/tasks")
def listar(request: Request,
           status: Annotated[str, Query(max_length=32)] = "pending",
           since: Annotated[int, Query(ge=0, le=9223372036854775807)] = 0,
           db: Session = Depends(get_db),
           x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:read")
    _expirar(db)
    q = db.query(AgentTask).filter(AgentTask.id > since)
    # S-283: status=Pending voltava vazio (parecia fila vazia)
    status = (status or "").strip().lower()
    # S-317: status com typo voltava lista vazia silenciosa, igual a
    # fila vazia de verdade. Fora do enum conhecido -> 422; vazio
    # segue listando tudo.
    if status and status not in ("pending", "claimed", "done",
                                 "blocked", "failed"):
        raise HTTPException(
            422, "status must be pending|claimed|done|blocked|failed")
    if status:
        q = q.filter(_status_e(status))  # S-605
    tarefas = q.order_by(AgentTask.id).limit(50).all()
    return {"tasks": [_task_out(t) for t in tarefas],
            "cursor": tarefas[-1].id if tarefas else since}


@router.get("/tasks/{task_id}")
def detalhe(task_id: _IdPath, request: Request, db: Session = Depends(get_db),
            x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:read")
    _expirar(db)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    # S-160 (L8): historico limitado as ultimas respostas; tarefa
    # antiga com milhares de linhas nao devolve tudo a cada GET.
    total = (db.query(AgentResponse)
             .filter(AgentResponse.task_id == task_id).count())
    hist = (db.query(AgentResponse).filter(AgentResponse.task_id == task_id)
            .order_by(AgentResponse.id.desc()).limit(_HISTORICO_MAX).all())
    hist.reverse()
    out = _task_out(t)
    out["history"] = [{"id": r.id, "author": _texto(r.author),
                       "kind": _texto(r.kind),  # S-581: idem _task_out
                       "body": _texto(r.body),
                       "created_at": r.created_at.isoformat() if r.created_at else None}
                      for r in hist]
    out["history_total"] = total
    out["history_truncated"] = total > len(hist)
    return out


@router.post("/tasks/{task_id}/claim")
def claim(task_id: _IdPath, request: Request, db: Session = Depends(get_db),
          x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:claim")
    _expirar(db)
    # S-390: claim atomico e com teto. Check-then-act deixava dois
    # claims simultaneos incrementarem attempts duas vezes pela
    # mesma tentativa (sqlite sem lock; no Postgres o skip_locked
    # devolvia 404), e pending ja no teto (legado) claimava para
    # attempts 4, 5... sem nunca virar blocked. Attempts
    # negativo/NULL legado normaliza para a 1a tentativa.
    stmt = (update(AgentTask)
            .where(AgentTask.id == task_id,
                   _status_e("pending"),  # S-605
                   func.coalesce(AgentTask.attempts, 0) < MAX_ATTEMPTS)
            .values(status="claimed",
                    attempts=case(
                        (or_(AgentTask.attempts.is_(None),
                             AgentTask.attempts < 0), 1),
                        else_=AgentTask.attempts + 1),
                    claimed_by=k.agent,
                    lease_expires_at=(datetime.utcnow()
                                      + timedelta(minutes=LEASE_MIN))))
    if db.execute(stmt).rowcount != 1:
        db.rollback()
        t = db.get(AgentTask, task_id)
        if not t:
            raise HTTPException(404, "not found")
        if _status_legado(t.status) == "pending" and _inteiro_legado(t.attempts) >= MAX_ATTEMPTS:  # S-605
            t.status = "blocked"
            t.claimed_by = ""
            t.lease_expires_at = None
            db.add(AgentResponse(
                task_id=t.id, author="system", kind="expiracao",
                body=(f"Teto de {MAX_ATTEMPTS} tentativas ja atingido; "
                      "tarefa blocked/dead-letter, sem novo claim.")))
        # S-509: pending com attempts texto nao casa o UPDATE
        # atomico (comparacao de tipo no SQL) e ficava em 409
        # eterno; claim manual ainda atomico pelo status pending.
        if _status_legado(t.status) == "pending" and not isinstance(t.attempts, int):  # S-605
            stmt_legado = (update(AgentTask)
                           .where(AgentTask.id == task_id,
                                  _status_e("pending"))  # S-605
                           .values(status="claimed",
                                   attempts=_inteiro_legado(t.attempts) + 1,
                                   claimed_by=k.agent,
                                   lease_expires_at=(datetime.utcnow()
                                                     + timedelta(minutes=LEASE_MIN))))
            if db.execute(stmt_legado).rowcount == 1:
                _audit(db, k, "tasks:claim", task_id, "claimed", request)
                db.commit()
                t = db.get(AgentTask, task_id)
                db.refresh(t)
                return _task_out(t)
            db.rollback()
        _audit(db, k, "tasks:claim", task_id, "conflict", request)
        db.commit()
        raise HTTPException(409, "already claimed")
    _audit(db, k, "tasks:claim", task_id, "claimed", request)
    db.commit()
    t = db.get(AgentTask, task_id)
    db.refresh(t)
    return _task_out(t)


@router.post("/tasks/{task_id}/heartbeat")
def heartbeat(task_id: _IdPath, request: Request, db: Session = Depends(get_db),
              x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:claim")
    _expirar(db)  # lease vencido não revive por heartbeat
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    # S-618: claimed_by gravado com caixa/espaco casa o dono
    if _status_legado(t.status) != "claimed" \
            or _status_legado(t.claimed_by) != k.agent:  # S-605
        raise HTTPException(409, "not claimed by you")
    t.lease_expires_at = datetime.utcnow() + timedelta(minutes=LEASE_MIN)
    db.commit()
    return {"id": t.id, "lease_expires_at": t.lease_expires_at.isoformat()}


@router.post("/tasks/{task_id}/responses")
async def responder(task_id: _IdPath, request: Request, db: Session = Depends(get_db),
                    x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:respond")
    dados = await _payload(request)
    _expirar(db)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    if (_status_legado(t.status) != "claimed"  # S-605
            or _status_legado(t.claimed_by) != k.agent  # S-618
            or not t.lease_expires_at
            # S-448: lease aware (timestamptz) normaliza p/ UTC naive
            or _sem_tz(t.lease_expires_at) < datetime.utcnow()):
        _audit(db, k, "tasks:respond", task_id, "conflict", request)
        db.commit()
        raise HTTPException(409, "task not claimed by you or lease expired")
    resultado = (_texto(dados.get("result")).strip().lower() or "done")
    if resultado not in ("done", "failed", "blocked"):
        raise HTTPException(422, "result must be done|failed|blocked")
    db.add(AgentResponse(task_id=task_id, author=k.agent, kind="entrega",
                         body=_texto(dados.get("body"))))
    if resultado == "failed" and _inteiro_legado(t.attempts) < MAX_ATTEMPTS:  # S-509
        t.status = "pending"
        t.claimed_by = ""
    elif resultado == "failed":
        t.status = "blocked"
        t.claimed_by = ""
    else:
        t.status = resultado
    t.lease_expires_at = None
    _audit(db, k, "tasks:respond", task_id, resultado, request)
    db.commit()
    db.refresh(t)
    return _task_out(t)


@router.post("/tasks/{task_id}/audit")
async def auditar(task_id: _IdPath, request: Request, db: Session = Depends(get_db),
                  x_agent_key: str | None = Header(default=None, max_length=512)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:audit")
    dados = await _payload(request)
    _expirar(db)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    if _status_legado(t.status) != "done":  # S-605
        _audit(db, k, "tasks:audit", task_id, "conflict", request)
        db.commit()
        raise HTTPException(409, "task not awaiting audit")
    veredito = _texto(dados.get("verdict")).strip().lower()
    if veredito not in ("approved", "reproved"):
        raise HTTPException(422, "verdict must be approved|reproved")
    if veredito == "approved":
        # S-160 (L8): approved repetido e idempotente; sem isso cada
        # chamada gravava resposta + auditoria novas sem fim.
        # S-316: idempotente so se a ULTIMA resposta (entrega ou
        # auditoria) ja for um approved — approved antigo com
        # reproved/reentrega depois nao pode engolir a reaprovacao.
        _ultima = (db.query(AgentResponse)
                   .filter(AgentResponse.task_id == task_id,
                           AgentResponse.kind.in_(("auditoria", "entrega")))
                   .order_by(AgentResponse.id.desc())
                   .first())
        if (_ultima is not None and _ultima.kind == "auditoria"
                and (_ultima.body or "").startswith("approved:")):
            return _task_out(t)
    db.add(AgentResponse(task_id=task_id, author=k.agent, kind="auditoria",
                         body=f"{veredito}: {_texto(dados.get('body'))}"))
    if veredito == "reproved":
        esgotou = _inteiro_legado(t.attempts) >= MAX_ATTEMPTS  # S-509
        t.status = "blocked" if esgotou else "pending"
        t.claimed_by = ""
        t.lease_expires_at = None
        if esgotou:
            db.add(AgentResponse(
                task_id=task_id, author="system", kind="expiracao",
                body=(f"Teto de {MAX_ATTEMPTS} tentativas atingido após "
                      "reprovação; tarefa blocked/dead-letter, sem loop.")))
    _audit(db, k, "tasks:audit", task_id, veredito, request)
    db.commit()
    db.refresh(t)
    return _task_out(t)
