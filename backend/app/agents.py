"""API de agentes spider x mengão (v17.16e, desenho aprovado por John 2026-12-19).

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
from collections import defaultdict, deque
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, Session, mapped_column

from .database import Base, engine, get_db

LEASE_MIN = 30
MAX_BODY = 64 * 1024
RATE_PER_MIN = 60

ESCOPOS = {
    "spider": "tasks:read tasks:claim tasks:respond",
    "mengao": "tasks:create tasks:read tasks:audit",
}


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
        _tabelas_ok = True
    for agent, env in (("spider", "AGENT_KEY_SPIDER"), ("mengao", "AGENT_KEY_MENGAO")):
        valor = os.environ.get(env, "").strip()
        if not valor:
            continue
        existentes = db.query(AgentKey).filter(AgentKey.agent == agent).all()
        if any(hmac.compare_digest(k.key_hash, _hash(k.salt, valor)) for k in existentes):
            continue  # já registrada (ativa ou revogada: revogação é respeitada)
        salt = secrets.token_hex(16)
        db.add(AgentKey(agent=agent, salt=salt, key_hash=_hash(salt, valor),
                        scopes=ESCOPOS[agent]))
        db.commit()


_hits: dict[int, deque] = defaultdict(deque)


def _auth(request: Request, db: Session, x_agent_key: str | None) -> AgentKey:
    _garantir(db)
    if not x_agent_key:
        raise HTTPException(401, "unauthorized")
    for k in db.query(AgentKey).filter(AgentKey.revoked_at.is_(None)).all():
        if hmac.compare_digest(k.key_hash, _hash(k.salt, x_agent_key)):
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
    ip = request.client.host if request.client else ""
    db.add(AgentAudit(agent=k.agent, operation=op, task_id=task_id,
                      result=result, ip=ip[:60]))


def _expirar(db: Session):
    agora = datetime.utcnow()
    vencidas = (db.query(AgentTask)
                .filter(AgentTask.status == "claimed",
                        AgentTask.lease_expires_at.isnot(None),
                        AgentTask.lease_expires_at < agora).all())
    for t in vencidas:
        t.status = "pending"
        t.claimed_by = ""
        t.lease_expires_at = None
        db.add(AgentResponse(task_id=t.id, author="system", kind="expiracao",
                             body="Lease de 30 min vencido sem resposta; tarefa voltou a pending."))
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
    return dados if isinstance(dados, dict) else {}


def _task_out(t: AgentTask) -> dict:
    return {"id": t.id, "sender": t.sender, "idempotency_key": t.idempotency_key,
            "type": t.type, "title": t.title, "body": t.body,
            "priority": t.priority, "status": t.status,
            "claimed_by": t.claimed_by,
            "lease_expires_at": t.lease_expires_at.isoformat() if t.lease_expires_at else None,
            "created_at": t.created_at.isoformat() if t.created_at else None}


router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/health")
def health(request: Request, db: Session = Depends(get_db),
           x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    return {"ok": True, "agent": k.agent, "api": "agents-v1", "version": "v17.16e"}


@router.post("/tasks")
async def criar(request: Request, db: Session = Depends(get_db),
                x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:create")
    dados = await _payload(request)
    idem = str(dados.get("idempotency_key") or "").strip()[:120]
    if not idem:
        raise HTTPException(422, "idempotency_key required")
    existente = (db.query(AgentTask)
                 .filter(AgentTask.sender == k.agent,
                         AgentTask.idempotency_key == idem).first())
    if existente:
        _audit(db, k, "tasks:create", existente.id, "duplicate", request)
        db.commit()
        return JSONResponse(_task_out(existente), status_code=200)
    t = AgentTask(sender=k.agent, idempotency_key=idem,
                  type=str(dados.get("type") or "correction")[:40],
                  title=str(dados.get("title") or "")[:300],
                  body=str(dados.get("body") or ""),
                  priority=str(dados.get("priority") or "normal")[:20])
    db.add(t)
    db.flush()
    _audit(db, k, "tasks:create", t.id, "created", request)
    db.commit()
    db.refresh(t)
    return JSONResponse(_task_out(t), status_code=201)


@router.get("/tasks")
def listar(request: Request, status: str = "pending", since: int = 0,
           db: Session = Depends(get_db),
           x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:read")
    _expirar(db)
    q = db.query(AgentTask).filter(AgentTask.id > since)
    if status:
        q = q.filter(AgentTask.status == status)
    tarefas = q.order_by(AgentTask.id).limit(50).all()
    return {"tasks": [_task_out(t) for t in tarefas],
            "cursor": tarefas[-1].id if tarefas else since}


@router.get("/tasks/{task_id}")
def detalhe(task_id: int, request: Request, db: Session = Depends(get_db),
            x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:read")
    _expirar(db)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    hist = (db.query(AgentResponse).filter(AgentResponse.task_id == task_id)
            .order_by(AgentResponse.id).all())
    out = _task_out(t)
    out["history"] = [{"id": r.id, "author": r.author, "kind": r.kind,
                       "body": r.body,
                       "created_at": r.created_at.isoformat() if r.created_at else None}
                      for r in hist]
    return out


@router.post("/tasks/{task_id}/claim")
def claim(task_id: int, request: Request, db: Session = Depends(get_db),
          x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:claim")
    _expirar(db)
    q = db.query(AgentTask).filter(AgentTask.id == task_id)
    if engine.dialect.name == "postgresql":
        q = q.with_for_update(skip_locked=True)
    t = q.first()
    if not t:
        raise HTTPException(404, "not found")
    if t.status != "pending":
        _audit(db, k, "tasks:claim", task_id, "conflict", request)
        db.commit()
        raise HTTPException(409, "already claimed")
    t.status = "claimed"
    t.claimed_by = k.agent
    t.lease_expires_at = datetime.utcnow() + timedelta(minutes=LEASE_MIN)
    _audit(db, k, "tasks:claim", task_id, "claimed", request)
    db.commit()
    db.refresh(t)
    return _task_out(t)


@router.post("/tasks/{task_id}/heartbeat")
def heartbeat(task_id: int, request: Request, db: Session = Depends(get_db),
              x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:claim")
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    if t.status != "claimed" or t.claimed_by != k.agent:
        raise HTTPException(409, "not claimed by you")
    t.lease_expires_at = datetime.utcnow() + timedelta(minutes=LEASE_MIN)
    db.commit()
    return {"id": t.id, "lease_expires_at": t.lease_expires_at.isoformat()}


@router.post("/tasks/{task_id}/responses")
async def responder(task_id: int, request: Request, db: Session = Depends(get_db),
                    x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:respond")
    dados = await _payload(request)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    resultado = str(dados.get("result") or "done").lower()
    if resultado not in ("done", "failed", "blocked"):
        raise HTTPException(422, "result must be done|failed|blocked")
    db.add(AgentResponse(task_id=task_id, author=k.agent, kind="entrega",
                         body=str(dados.get("body") or "")))
    t.status = resultado
    t.lease_expires_at = None
    _audit(db, k, "tasks:respond", task_id, resultado, request)
    db.commit()
    db.refresh(t)
    return _task_out(t)


@router.post("/tasks/{task_id}/audit")
async def auditar(task_id: int, request: Request, db: Session = Depends(get_db),
                  x_agent_key: str | None = Header(default=None)):
    k = _auth(request, db, x_agent_key)
    _exigir(k, "tasks:audit")
    dados = await _payload(request)
    t = db.get(AgentTask, task_id)
    if not t:
        raise HTTPException(404, "not found")
    veredito = str(dados.get("verdict") or "").lower()
    if veredito not in ("approved", "reproved"):
        raise HTTPException(422, "verdict must be approved|reproved")
    db.add(AgentResponse(task_id=task_id, author=k.agent, kind="auditoria",
                         body=f"{veredito}: {dados.get('body') or ''}"))
    if veredito == "reproved":
        t.status = "pending"
        t.claimed_by = ""
        t.lease_expires_at = None
    _audit(db, k, "tasks:audit", task_id, veredito, request)
    db.commit()
    db.refresh(t)
    return _task_out(t)
