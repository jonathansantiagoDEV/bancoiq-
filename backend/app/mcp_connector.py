"""Conector MCP do Editalize (ideia do John, 2026-12-21): qualquer IA
compatível com MCP (Streamable HTTP / JSON-RPC) lê, com a chave da
própria conta, o edital, o progresso, as questões e a lei seca do aluno.

Segurança:
- A chave nasce só logado (sessão Bearer da conta), é mostrada UMA vez
  e no banco fica só hash com sal (prefixo público p/ localizar).
- Ferramentas SOMENTE LEITURA: nenhuma escreve, apaga ou responde
  questão pela conta. Gabarito só sai se a IA pedir explicitamente
  (incluir_gabarito) e só de questão verificada fora de curadoria.
- Escopo é sempre a conta dona da chave; o acervo base compartilhado
  só entra se a conta tiver ativado o banco pessoal (S-091, mesma
  regra do site: conta nova nasce zerada). Nenhum id de usuário vem
  do cliente.
- Rate limit por chave e por IP; auditoria sem conteúdo dos argumentos.
- Revogar é imediato (revoked_at) e a chave revogada nunca volta.
Tabelas novas e aditivas (mcp_keys/mcp_audit); nada existente é alterado.
"""
import hashlib
import hmac
import json
import re
import secrets
import time
import unicodedata
from collections import defaultdict, deque
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import (Boolean, DateTime, Integer, String, Text, cast,
                        func)
from sqlalchemy.orm import Mapped, Session, defer, mapped_column

from .database import Base, engine, get_db
from .models import Attempt, LegalText, LocalClaim, Question, RevisaoEspacada, SessaoEstudo, User
from .services import auth as auth_svc
from .services import banco as banco_svc
from .services import lei_seca
from .services import sessoes_estudo as sessoes_svc

router = APIRouter(tags=["mcp"])

# S-144: id de caminho com faixa (padrao S-137 do main.py): inteiro
# acima do bigint ia direto a query e estourava no Postgres (500)
# em vez do 404 amigavel. Gigante recusa 422 antes do handler.
_IdPath = Annotated[int, Path(ge=1, le=9223372036854775807)]

OWNER_BASE = "local-dev"
MAX_CHAVES_ATIVAS = 5
RATE_CHAVE_MIN = 120
RATE_IP_MIN = 240
MAX_BODY = 64 * 1024
PROTOCOLO = "2025-03-26"
ESCOPOS = "edital:read progresso:read questoes:read lei:read"


class McpKey(Base):
    __tablename__ = "mcp_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    nome: Mapped[str] = mapped_column(String(80), default="Minha IA")
    prefixo: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    salt: Mapped[str] = mapped_column(String(64))
    key_hash: Mapped[str] = mapped_column(String(128))
    scopes: Mapped[str] = mapped_column(String(200), default=ESCOPOS)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class McpAudit(Base):
    __tablename__ = "mcp_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    key_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    ferramenta: Mapped[str] = mapped_column(String(60))
    resultado: Mapped[str] = mapped_column(String(20))  # ok | erro
    ip: Mapped[str] = mapped_column(String(60), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


_tabelas_ok = False


def _garantir():
    global _tabelas_ok
    if not _tabelas_ok:
        Base.metadata.create_all(bind=engine, tables=[McpKey.__table__, McpAudit.__table__])
        _tabelas_ok = True


def _hash(salt: str, segredo: str) -> str:
    return hashlib.sha256(f"{salt}:{segredo}".encode()).hexdigest()


_hits_chave: dict[int, deque] = defaultdict(deque)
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
        key=lambda c: (len(_hits_ip[c]) >= RATE_IP_MIN,
                       _hits_ip[c][-1] if _hits_ip[c] else 0.0))
    for chave in ordenadas[:len(_hits_ip) - alvo]:
        del _hits_ip[chave]


def _rate(fila: deque, teto: int):
    agora = time.time()
    while fila and fila[0] < agora - 60:
        fila.popleft()
    if len(fila) >= teto:
        raise HTTPException(429, "Muitas chamadas em um minuto. Espere um pouco.")
    fila.append(agora)


def _ip(request: Request) -> str:
    # S-021, mesmo critério do login (P1.6): atrás do proxy do Render,
    # o IP real é o ÚLTIMO do X-Forwarded-For (acrescentado pelo
    # proxy); o começo da cadeia pode ser forjado pelo cliente e
    # zerava o balde do rate limit por IP / forjava a auditoria.
    # S-143: so a cauda importa (ultimo item, do proxy); cadeia
    # forjada gigante nao e dividida inteira.
    partes = [p.strip() for p in
              request.headers.get("x-forwarded-for", "")[-512:].split(",")
              if p.strip()]
    if partes:
        return partes[-1][:60]
    return request.client.host if request.client else ""


def _rate_ip(request: Request):
    # S-038: cobranca central por IP, com teto de chaves depois.
    try:
        _rate(_hits_ip[_ip(request)], RATE_IP_MIN)
    finally:
        _limitar_chaves_hits_ip()


def _usuario_sessao(authorization: str = Header("", max_length=512), db: Session = Depends(get_db)) -> User:
    cab = (authorization or "").strip()
    token = cab[7:].strip() if cab.lower().startswith("bearer ") else ""
    user = auth_svc.usuario_do_token(db, token) if token else None
    if not user:
        raise HTTPException(401, "Entre na sua conta para gerenciar o conector.")
    return user


_SEM_ARG = object()


def _chave_out(k: McpKey, criada=_SEM_ARG, ultimo=_SEM_ARG,
               revogada_bruta=_SEM_ARG) -> dict:
    # S-865: datas legadas pelo CAST (criada/ultimo/revogada
    # crus): ilegivel vale None, legivel em texto/BLOB vale a
    # data, revoked_at vazio e nao revogada (padrao S-805) --
    # o load cru estourava no processor DateTime ao listar.
    if criada is _SEM_ARG:
        criada = k.created_at
    if ultimo is _SEM_ARG:
        ultimo = k.last_used_at
    if revogada_bruta is _SEM_ARG:
        revogada_bruta = k.revoked_at
    criada_dt = _data_legada(_texto_legado(criada)
                             if isinstance(criada, bytes) else criada)
    ultimo_dt = _data_legada(_texto_legado(ultimo)
                             if isinstance(ultimo, bytes) else ultimo)
    revogada = bool(revogada_bruta.strip()
                    if isinstance(revogada_bruta, (str, bytes))
                    else revogada_bruta)
    return {
        "id": k.id, "nome": _texto_legado(k.nome),
        "prefixo": _texto_legado(k.prefixo),
        "criada_em": criada_dt.isoformat() + "Z" if criada_dt else None,
        "ultimo_uso_em": ultimo_dt.isoformat() + "Z" if ultimo_dt else None,
        "revogada": revogada,
    }


def _chaves_com_datas(db: Session):
    """S-865: McpKey com as datas pelo CAST + defer (padrao
    S-842/S-855) -- data legada ilegivel/BLOB nao derruba
    listar/revogar/autenticar."""
    return (db.query(McpKey, cast(McpKey.created_at, String),
                     cast(McpKey.last_used_at, String),
                     cast(McpKey.revoked_at, String))
            .options(defer(McpKey.created_at),
                     defer(McpKey.last_used_at),
                     defer(McpKey.revoked_at)))


class NovaChaveIn(BaseModel):
    # S-145: teto generoso (handler trunca em 80); sem ele nome
    # gigante era stripado inteiro antes da truncagem.
    nome: str = Field(default="Minha IA", max_length=1000)


@router.get("/mcp/chaves")
def listar_chaves(request: Request, user: User = Depends(_usuario_sessao), db: Session = Depends(get_db)):
    _rate_ip(request)  # S-059: listar tambem tinha loop sem teto
    _garantir()
    chaves = (_chaves_com_datas(db)  # S-865
              .filter(McpKey.user_id == user.id)
              .order_by(McpKey.id.desc()).all())
    return {"chaves": [_chave_out(k, criada, ultimo, revogada)
                       for k, criada, ultimo, revogada in chaves],
            "endereco": "/mcp", "max_ativas": MAX_CHAVES_ATIVAS}


@router.post("/mcp/chaves")
def gerar_chave(data: NovaChaveIn, request: Request,
                user: User = Depends(_usuario_sessao), db: Session = Depends(get_db)):
    _garantir()
    _rate_ip(request)
    # S-865: revoked_at vazio legado tambem e ativa (padrao S-805).
    ativas = (db.query(func.count(McpKey.id))
              .filter(McpKey.user_id == user.id,
                      func.coalesce(func.trim(
                          cast(McpKey.revoked_at, String)), "") == "")
              .scalar() or 0)
    if ativas >= MAX_CHAVES_ATIVAS:
        raise HTTPException(400, f"Você já tem {MAX_CHAVES_ATIVAS} chaves ativas. "
                                 "Revogue uma antes de gerar outra.")
    nome = (data.nome or "Minha IA").strip()[:80] or "Minha IA"
    prefixo = secrets.token_hex(6)
    segredo = secrets.token_urlsafe(32)
    salt = secrets.token_hex(16)
    k = McpKey(user_id=user.id, nome=nome, prefixo=prefixo, salt=salt,
               key_hash=_hash(salt, segredo))
    db.add(k)
    db.commit()
    db.refresh(k)
    # A chave completa só existe nesta resposta. Depois, só o hash.
    return {**_chave_out(k), "chave": f"edt_{prefixo}.{segredo}", "endereco": "/mcp"}


@router.delete("/mcp/chaves/{chave_id}")
def revogar_chave(chave_id: _IdPath, request: Request,
                  user: User = Depends(_usuario_sessao),
                  db: Session = Depends(get_db)):
    _rate_ip(request)  # S-059: revogar tambem tinha loop sem teto
    _garantir()
    linha = (_chaves_com_datas(db)  # S-865
             .filter(McpKey.id == chave_id,
                     McpKey.user_id == user.id).first())
    if not linha:
        raise HTTPException(404, "Chave não encontrada nesta conta.")
    k, criada, ultimo, revogada = linha
    if not (revogada.strip() if isinstance(revogada, str) else revogada):
        k.revoked_at = datetime.utcnow()
        revogada = k.revoked_at
        # S-865: saida montada antes do commit -- o expire
        # recarregaria created_at legado ilegivel no acesso.
        saida = {"ok": True, **_chave_out(k, criada, ultimo, revogada)}
        db.commit()
        return saida
    return {"ok": True, **_chave_out(k, criada, ultimo, revogada)}


def _auth_chave(request: Request, db: Session) -> tuple[McpKey, User]:
    _garantir()
    _rate_ip(request)
    cab = (request.headers.get("authorization") or "").strip()
    bruto = cab[7:].strip() if cab.lower().startswith("bearer ") else ""
    bruto = bruto or (request.headers.get("x-editalize-key") or "").strip()
    if len(bruto) > 512:  # S-142: gigante recusa antes de regex/hash
        raise HTTPException(401, "unauthorized")
    m = re.fullmatch(r"edt_([0-9a-f]{12})\.([A-Za-z0-9_\-]{20,})", bruto or "")
    if not m:
        raise HTTPException(401, "unauthorized")
    # S-865: prefixo/salt/key_hash em BLOB legivel casam pelo
    # CAST/decodificacao (padrao S-744); revoked_at vazio e nao
    # revogada e datas legadas nao derrubam a autenticacao.
    linha = (_chaves_com_datas(db)
             .filter(cast(McpKey.prefixo, String) == m.group(1))
             .first())
    k = linha[0] if linha else None
    revogada = linha[3] if linha else None
    if not k or (revogada.strip() if isinstance(revogada, str)
                 else revogada) \
            or not hmac.compare_digest(
                _texto_legado(k.key_hash),
                _hash(_texto_legado(k.salt), m.group(2))):
        raise HTTPException(401, "unauthorized")
    user = (db.query(User)
            .options(defer(User.created_at),
                     defer(User.termos_aceitos_em))  # S-817
            .filter(User.id == k.user_id).first())
    if not user:
        raise HTTPException(401, "unauthorized")
    # S-737: chave MCP nao fura o acesso pago; conta sem entitlement
    # (e nao-admin) nao le dados pela IA conectada.
    from .services import comercial as _comercial
    if not _comercial.tem_acesso(db, user):
        raise HTTPException(403, "Acesso não liberado para esta conta.")
    _rate(_hits_chave[k.id], RATE_CHAVE_MIN)
    return k, user


def _sem_acento(s: str) -> str:
    # S-593: campo legado nao-texto (BLOB) vale vazio no casamento,
    # sem derrubar a busca da ferramenta com TypeError.
    if not isinstance(s, str):
        return ""
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def _float_json_legado(texto):
    # S-619: 1e999 gravado vira Infinity pelo parse_float;
    # nao-finito vale null, so ele (classe S-594/S-607).
    valor = float(texto)
    return valor if valor == valor and abs(valor) != float("inf") else None


_AFIRMATIVOS = ("true", "1", "sim")
_NEGATIVOS = ("false", "0", "nao", "não")


def _bool_legado(valor) -> bool | None:
    """S-629: booleano legado fora de 0/1 ("false"/"true" em
    texto, 2 de coluna antiga) lido pelo ORM vira True sempre
    (bool("false")) e o CAST p/ inteiro le 'true' como 0. A
    leitura e pelo CAST p/ texto + este helper (padrao S-595):
    afirmativo/negativo explicito vale, resto vale None."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return True if valor == 1 else False if valor == 0 else None
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto in _AFIRMATIVOS:
            return True
        if texto in _NEGATIVOS:
            return False
    return None


def _flag_texto(coluna):
    """CAST p/ texto normalizado da flag legada (S-629)."""
    return func.lower(func.trim(cast(coluna, String)))


def _flag_afirmativa(coluna):
    return _flag_texto(coluna).in_(_AFIRMATIVOS)


def _flag_nao_afirmativa(coluna):
    # NULL/lixo nao e afirmativo: coalesce p/ '' fora da lista.
    return func.coalesce(_flag_texto(coluna), "").notin_(_AFIRMATIVOS)


def _data_legada(valor) -> datetime | None:
    """S-717: data legada lida pelo CAST p/ texto — lixo/BLOB
    em coluna DateTime estourava no processador do SQLAlchemy
    e aware no extremo estourava o astimezone cru. Data de
    verdade vale (aware converte p/ UTC ingenuo, extremo
    clampa no limite, padrao S-628); resto vale ausente."""
    from datetime import timedelta, timezone
    if isinstance(valor, str):
        texto = valor.strip()
        if texto.endswith(("Z", "z")):
            texto = texto[:-1] + "+00:00"
        try:
            valor = datetime.fromisoformat(texto)
        except ValueError:
            return None
    if not isinstance(valor, datetime):
        return None
    if valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            return (datetime.max if valor.utcoffset() < timedelta(0)
                    else datetime.min)
    return valor


def _concurso(user: User) -> dict | None:
    try:
        # S-619: concurso legado com NaN/1e999 saia cru na
        # ferramenta edital (JSON invalido p/ a IA); saneia na
        # leitura, sem esconder o concurso.
        c = json.loads(getattr(user, "concurso_json", "") or "",
                       parse_constant=lambda _c: None,
                       parse_float=_float_json_legado)
        return c if isinstance(c, dict) and c.get("nome") else None
    except Exception:
        return None


def _ferramenta_edital(db: Session, user: User, args: dict) -> dict:
    c = _concurso(user)
    if not c:
        return {"concurso": None,
                "aviso": "Esta conta ainda não cadastrou um concurso/edital no Editalize."}
    return {"concurso": c}


def _donos_conta(db: Session, user: User) -> list[str]:
    """S-364: donos da conta = user:<id> + aluno:<id> vinculados
    (LocalClaim), mesmo escopo da LGPD (S-304): dado gravado
    deslogado no aparelho vinculado e da conta. Vinculo de outra
    conta nunca entra."""
    from sqlalchemy import inspect as _inspect
    try:
        if not _inspect(db.bind).has_table(LocalClaim.__tablename__):
            return [f"user:{user.id}"]  # sem tabela, so a conta
    except Exception:
        return [f"user:{user.id}"]
    vinculados = [local_id for (local_id,) in
                  db.query(LocalClaim.local_id)
                  .filter(LocalClaim.user_id == user.id).all()]
    return [f"user:{user.id}", *vinculados]


def _ferramenta_progresso(db: Session, user: User, args: dict) -> dict:
    donos = _donos_conta(db, user)  # S-364
    # S-336: mesma populacao de por_disciplina (join Question);
    # tentativa orfa nao entra no denominador.
    # S-385: cast do booleano legado (2/-1 no SQLite) virava
    # 200%/negativo; acertos clampados em [0, respostas] abaixo.
    # S-629: is_correct em texto ('true'/'false') pelo CAST p/
    # texto — CAST p/ inteiro lia 'true' como 0 e o acerto
    # sumia. Numerico legado fora de 0/1 preserva o clamp do
    # S-385 (2 = 1 acerto, nunca 200%).
    def _eh_acerto(bruto) -> bool:
        ok = _bool_legado(bruto)
        if ok is not None:
            return ok
        texto = bruto.strip() if isinstance(bruto, str) else ""
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        return bool(digitos.isascii() and digitos.isdigit()
                    and len(digitos) <= 18 and int(texto) > 0)
    # S-466: tentativa sem gabarito (is_correct=None) nao e resposta
    # no denominador, igual ao site (cockpit/revisao isnot(None)).
    agrupado: dict = {}
    total = certas = 0
    for disciplina, bruto in (
            db.query(Question.subject, cast(Attempt.is_correct, String))
            .join(Question, Question.id == Attempt.question_id)
            .filter(Attempt.owner_id.in_(donos),
                    Attempt.is_correct.isnot(None)).all()):
        acerto = 1 if _eh_acerto(bruto) else 0
        total += 1
        certas += acerto
        alvo = agrupado.setdefault(disciplina, [0, 0])
        alvo[0] += 1
        alvo[1] += acerto
    certas = max(0, min(total, certas))
    por_disciplina = []
    linhas = [(disciplina, n, ok)
              for disciplina, (n, ok) in agrupado.items()]
    for disciplina, n, ok in sorted(linhas, key=lambda x: -x[1]):
        ok = max(0, min(n, ok))  # S-385: clamp
        # S-582: disciplina legada fora de texto (BLOB) vale vazia;
        # crua derrubava o JSON da resposta da ferramenta.
        por_disciplina.append({"disciplina": disciplina
                               if isinstance(disciplina, str) else "",
                               "respostas": n, "acertos": ok,
                               "acerto_pct": round(100 * ok / n) if n else None})
    # S-629: concluida em texto ('false') nao casava o is_(False)
    # e a revisao vencida sumia do resumo; pelo CAST p/ texto,
    # so concluida afirmativa sai da contagem (padrao S-595).
    # S-717: vencimento pelo CAST p/ texto + _data_legada —
    # lixo/BLOB/extremo nao derruba a ferramenta.
    _agora_rev = datetime.utcnow()
    vencidas = sum(
        1 for concluida, vencimento in (
            db.query(cast(RevisaoEspacada.concluida, String),
                     cast(RevisaoEspacada.vencimento, String))
            .filter(RevisaoEspacada.owner_id.in_(donos)).all())
        if _bool_legado(concluida) is not True
        and (_venc := _data_legada(vencimento)) is not None
        and _venc <= _agora_rev)
    # S-385: clamp 0..12h por sessao (S-287) e sessao com inicio
    # no futuro fora (S-167); somar a duracao crua contava legado
    # negativo, sessao de 100h e estudo que ainda nao aconteceu.
    from datetime import timedelta
    agora = datetime.utcnow()
    segundos = 0
    for duracao, iniciado_bruto in (
            db.query(SessaoEstudo.duracao_segundos,
                     cast(SessaoEstudo.iniciado_em, String))
            .filter(SessaoEstudo.owner_id.in_(donos)).all()):
        iniciado = _data_legada(iniciado_bruto)  # S-717
        if iniciado is not None \
                and iniciado > agora + timedelta(minutes=5):
            continue
        # S-582: duracao legada fora de tipo (texto/lixo) via o
        # mesmo helper da sessao (S-521); crua estourava o min/max.
        segundos += max(0, min(sessoes_svc.DURACAO_MAX_SEGUNDOS,
                               sessoes_svc._segundos_legado(duracao)
                               or 0))
    minutos = segundos // 60
    return {"respostas": total or 0, "acertos": int(certas or 0),
            "acerto_pct": round(100 * (certas or 0) / total) if total else None,
            "por_disciplina": por_disciplina,
            "revisoes_vencidas": vencidas, "minutos_estudo_registrados": int(minutos or 0)}


def _gabarito_respondivel(q: Question) -> str | None:
    """S-188: gabarito normalizado so se a questao da para responder:
    enunciado com texto, gabarito em A-E (minuscula normaliza, como
    S-183/S-185) e alternativa do gabarito com texto. Legada fora
    disso nao sai para a IA do aluno como questao resolvivel nem
    com gabarito invalido como verdade.
    S-593: campo nao-texto legado (BLOB/int) vale vazio, igual
    as outras telas (S-510/S-544); cru derrubava o JSON da
    ferramenta e o casamento sem acento."""
    if not _texto(q.statement).strip():
        return None
    gab = _texto(q.correct_option).strip().upper()
    if gab not in tuple("ABCDE"):
        return None
    if not _texto(getattr(q, f"option_{gab.lower()}", "")).strip():
        return None
    return gab


def _ano_legado(valor) -> int | None:
    """S-593: year em texto numerico vale como numero; lixo/NaN
    vira None (sem inventar ano), como no pacote offline."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        if digitos.isascii() and digitos.isdigit() and len(digitos) <= 18:
            return int(texto)
    return None


def _questao_out(q: Question, gabarito: bool) -> dict:
    # S-593: apoio nao-texto degrada so ele (vazio/None).
    out = {"id": q.id, "disciplina": _texto(q.subject),
           "assunto": _texto(q.topic), "banca": _texto(q.exam_board),
           "ano": _ano_legado(q.year), "orgao": _texto(q.orgao) or None,
           "cargo": _texto(q.cargo) or None,
           "fonte": _texto(q.fonte) or None,
           "enunciado": _texto(q.statement),
           "alternativas": {letra: _texto(getattr(q, f"option_{letra.lower()}"))
                            for letra in "ABCDE"
                            if _texto(getattr(q, f"option_{letra.lower()}"))}}
    gab = _gabarito_respondivel(q) if gabarito else None
    if gab:
        out["gabarito"] = gab
        out["comentario"] = _texto(q.explanation) or None
        out["base_legal"] = _texto(q.legal_basis) or None
    return out


def _limite_int(valor, padrao: int, minimo: int, maximo: int,
                nome: str = "limite") -> int:
    """S-065: limite vindo da IA do aluno. Aceita inteiro e texto
    numerico ("10"); o resto vira erro amigavel em portugues, nao o
    erro cru em ingles do int() ("invalid literal...")."""
    if valor is None or valor == "":
        return padrao
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise ValueError(f"O {nome} precisa ser um número inteiro entre {minimo} e {maximo}.")
    if isinstance(valor, float):
        # S-397: float integral (10.0, comum em cliente JSON que nao
        # distingue int/float) caia no int(str(valor)): "10.0"/"1e+30"
        # nao convertem e a ferramenta recusava o limite valido.
        if not valor.is_integer():
            raise ValueError(f"O {nome} precisa ser um número inteiro entre {minimo} e {maximo}.")
        return max(minimo, min(int(valor), maximo))
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        raise ValueError(f"O {nome} precisa ser um número inteiro entre {minimo} e {maximo}.")
    return max(minimo, min(numero, maximo))


def _texto(valor) -> str:
    """S-213: argumento nao-texto da IA vale vazio; str() virava o
    repr "['...']" no filtro/chave e zerava a busca."""
    return valor if isinstance(valor, str) else ""


def _texto_legado(valor) -> str:
    """S-855: campo gravado em BLOB legivel decodifica (padrao
    S-744/S-794); nao-texto vale vazio, sem derrubar a
    ferramenta no JSON/regex."""
    if isinstance(valor, bytes):
        return valor.decode("utf-8", "ignore")
    return valor if isinstance(valor, str) else ""


def _bool_explicito(valor) -> bool:
    """S-213: bool("false") e True e expunha o gabarito contra o
    pedido; so true explicito (bool ou texto) liga."""
    if valor is True:
        return True
    return isinstance(valor, str) and valor.strip().lower() in (
        "true", "1", "sim")

def _ferramenta_questoes(db: Session, user: User, args: dict) -> dict:
    limite = _limite_int(args.get("limite"), 10, 1, 30)
    gabarito = _bool_explicito(args.get("incluir_gabarito"))
    # S-091 (auditoria M3): base só com ativação explícita do banco
    # pessoal, igual ao site (owners_visiveis); antes o MCP lia o
    # acervo base de conta nova que nunca ativou.
    # S-364: questao pessoal do aparelho vinculado entra junto.
    donos = list(dict.fromkeys(
        banco_svc.owners_visiveis(db, f"user:{user.id}")
        + _donos_conta(db, user)))
    # S-629: flags em texto ('false'/'true') pelo CAST p/ texto;
    # is_(False)/is_(True) cru escondia questao boa legada.
    # S-842: created_at legado ilegivel fora do load (padrao
    # S-819) -- a Question inteira estourava no processor
    # DateTime e a ferramenta respondia erro para sempre.
    q = (db.query(Question)
         .options(defer(Question.created_at))
         .filter(Question.owner_id.in_(donos),
                 _flag_nao_afirmativa(Question.needs_review),
                 _flag_nao_afirmativa(Question.arquivada),
                 Question.correct_option.isnot(None)))
    if gabarito:
        q = q.filter(_flag_afirmativa(Question.answer_verified))
    disciplina = _sem_acento(_texto(args.get("disciplina")))
    assunto = _sem_acento(_texto(args.get("assunto")))
    texto = _sem_acento(_texto(args.get("texto")))
    # Filtro sem acento em memória sobre janela recente e limitada:
    # o acervo é de poucos milhares e o teto protege o servidor.
    # S-290: busca 1 a mais p/ saber se a janela cortou o acervo;
    # sem aviso, vazio/parcial parecia "nao existe" p/ a IA.
    candidatas = q.order_by(Question.id.desc()).limit(3001).all()
    janela_truncada = len(candidatas) > 3000
    candidatas = candidatas[:3000]
    achadas = []
    for item in candidatas:
        # S-188: so questao respondivel sai para a IA do aluno.
        if _gabarito_respondivel(item) is None:
            continue
        if disciplina and disciplina not in _sem_acento(item.subject):
            continue
        if assunto and assunto not in _sem_acento(item.topic):
            continue
        if texto and texto not in _sem_acento(item.statement):
            continue
        achadas.append(item)
        if len(achadas) >= limite:
            break
    saida = {"total_retornado": len(achadas),
             "questoes": [_questao_out(i, gabarito) for i in achadas],
             "janela_truncada": janela_truncada}
    if janela_truncada:
        saida["aviso"] = ("Busca limitada as 3000 questoes mais recentes "
                          "do acervo; pode haver mais questoes fora "
                          "desta janela. Refine disciplina/assunto/texto.")
    return saida


def _ferramenta_erros(db: Session, user: User, args: dict) -> dict:
    limite = _limite_int(args.get("limite"), 10, 1, 30)
    # S-277: mesmo escopo de donos visiveis das questoes (S-091) —
    # attempt cruzado (sync/importacao/legado) nao expoe questao
    # privada de outra conta com gabarito nos erros recentes.
    donos_conta = _donos_conta(db, user)  # S-364
    donos = list(dict.fromkeys(
        banco_svc.owners_visiveis(db, f"user:{user.id}") + donos_conta))
    # S-629: erro em texto ('false') pelo CAST p/ texto; o
    # is_(False) cru nao achava o erro legado.
    # S-842: idem questoes_buscar -- created_at da tentativa
    # pelo CAST + defer dos dois; data legivel vale a data,
    # ilegivel vale None (padrao S-717).
    linhas = (db.query(Attempt, Question,
                       cast(Attempt.created_at, String))
              .options(defer(Attempt.created_at),
                       defer(Question.created_at))
              .join(Question, Question.id == Attempt.question_id)
              .filter(Attempt.owner_id.in_(donos_conta),
                      Question.owner_id.in_(donos),
                      _flag_texto(Attempt.is_correct).in_(_NEGATIVOS))
              .order_by(Attempt.id.desc()).limit(limite).all())
    # S-629: flags pelo CAST — answer_verified='false' lido pelo
    # ORM vira True e o gabarito nao verificado vazava.
    _flags = {qid: (verificada, curadoria, arquivada)
              for qid, verificada, curadoria, arquivada in (
                  db.query(Question.id,
                           cast(Question.answer_verified, String),
                           cast(Question.needs_review, String),
                           cast(Question.arquivada, String))
                  .filter(Question.id.in_(
                      [q.id for _a, q, _c in linhas] or [0])).all())}
    erros = []
    for a, q, criada_em in linhas:
        # S-092 (auditoria M4): gabarito/comentário só de questão
        # verificada fora de curadoria, igual à ferramenta de
        # questões; antes gabarito não conferido saía como verdade.
        # S-188: gabarito invalido de legada tambem fica oculto.
        _verificada, _curadoria, _arquivada = _flags.get(
            q.id, (None, None, None))
        conferida = bool(_bool_legado(_verificada) is True
                         and _bool_legado(_curadoria) is not True
                         and _bool_legado(_arquivada) is not True
                         and _gabarito_respondivel(q))
        _quando = _data_legada(criada_em)  # S-842
        item = {"quando": _quando.isoformat() + "Z" if _quando else None,
                # S-593: idem _questao_out — nao-texto vale None
                "respondeu": _texto(a.selected_option) or None,
                **_questao_out(q, conferida)}
        if not conferida:
            item["aviso"] = ("Gabarito oculto: questão em curadoria ou "
                             "sem gabarito verificado no Editalize.")
        erros.append(item)
    return {"erros": erros}


def _ferramenta_lei_catalogo(db: Session, user: User, args: dict) -> dict:
    if not banco_svc.acervo_visivel(db, f"user:{user.id}"):
        # S-855: fetched_at fora do load; campos BLOB decodificam.
        proprias = (db.query(LegalText)
                    .options(defer(LegalText.fetched_at))
                    .filter(LegalText.owner_id == f"user:{user.id}").all())
        return {"normas": [{"chave": _texto_legado(r.key),
                            "titulo": _texto_legado(
                                getattr(r, "titulo", ""))
                            or _texto_legado(r.key),
                            "disciplina": _texto_legado(
                                getattr(r, "disciplina", "")),
                            "texto_disponivel": bool(
                                _texto_legado(r.content))}
                           for r in proprias]}
    baixadas = {r.key for r in db.query(LegalText.key)
                .filter(LegalText.owner_id == OWNER_BASE, LegalText.content != "").all()}
    normas = []
    for g in lei_seca.CATALOG:
        for t in g["topics"]:
            normas.append({"chave": t["key"], "titulo": t["title"],
                           "disciplina": g["subject"],
                           "texto_disponivel": t["key"] in baixadas or
                           ("cf88" in baixadas and t["key"] == "cf88-b")})
    return {"normas": normas}


def _ferramenta_lei_ler(db: Session, user: User, args: dict) -> dict:
    limite = _limite_int(args.get("limite_caracteres"), 12000, 500, 30000,
                         nome="limite de caracteres")
    chave = _texto(args.get("chave")).strip()
    if not banco_svc.acervo_visivel(db, f"user:{user.id}"):
        # S-855: idem catalogo -- fetched_at legado fora do load.
        row = (db.query(LegalText)
               .options(defer(LegalText.fetched_at))
               .filter(LegalText.owner_id == f"user:{user.id}", LegalText.key == chave).first())
        conteudo = _texto_legado(row.content) if row else ""
        if not row or not conteudo:
            raise ValueError("Norma não encontrada. Use lei_seca_catalogo para ver as chaves.")
        return {"chave": chave,
                "titulo": _texto_legado(getattr(row, "titulo", ""))
                or chave,
                "texto": conteudo[:limite]}
    entry = lei_seca.find_entry(chave)
    if not entry:
        raise ValueError("Norma não encontrada. Use lei_seca_catalogo para ver as chaves.")
    canonica = "cf88" if chave == "cf88-b" else chave
    # S-855: fetched_at pelo CAST + defer (padrao S-842) --
    # ilegivel vale None; content/url em BLOB legivel decodificam.
    linha = (db.query(LegalText, cast(LegalText.fetched_at, String))
             .options(defer(LegalText.fetched_at))
             .filter(LegalText.owner_id == OWNER_BASE,
                     LegalText.key == canonica).first())
    row, baixado_bruto = linha if linha else (None, None)
    texto = _texto_legado(row.content) if row else ""
    if not row or not texto:
        raise ValueError("O texto desta norma ainda não foi baixado no Editalize. "
                         "Abra a lei no site uma vez e tente de novo.")
    _art = args.get("artigo")
    # S-421: artigo bool (subclasse de int, classe S-215) caia no
    # texto vazio e devolvia a lei inteira em silencio, em vez de
    # erro como o float quebrado do S-414. Lista/dict seguem o
    # contrato do S-213 (nao-texto vale vazio).
    if isinstance(_art, bool):
        raise ValueError("Artigo invalido: informe o numero do artigo (ex.: 53).")
    # S-414: artigo=5.0 (float inteiro de cliente JSON) era
    # ignorado e devolvia a lei inteira; float quebrado e erro.
    if isinstance(_art, float) and not isinstance(_art, bool):
        if not _art.is_integer():
            raise ValueError("Artigo invalido: informe o numero do artigo (ex.: 53).")
        _art = int(_art)
    artigo = (str(_art) if isinstance(_art, int)
              and not isinstance(_art, bool)
              else _texto(_art)).strip()
    if artigo:
        # S-276: "Art. 5o" ordinal do Planalto nao casava (o \b apos o
        # numero falha antes do ordinal) e "Art. 5-A" casava como se
        # fosse o Art. 5. Ordinal opcional so no numero pelado e nada
        # de letra/digito/hifen colado depois do pedido.
        pedido = artigo.rstrip("\u00ba\u00b0").strip()
        if pedido.isdigit():
            padrao = rf"(?im)^\s*Art\.?\s*{pedido}(?:\u00ba|\u00b0)?(?![\w-])"
        else:
            padrao = rf"(?im)^\s*Art\.?\s*{re.escape(pedido)}(?![\w-])"
        m = re.search(padrao, texto)
        if not m:
            raise ValueError(f"Artigo {artigo} não encontrado no texto guardado desta norma.")
        resto = texto[m.start():]
        # S-386: procura o proximo artigo a partir do fim do
        # cabecalho casado; resto[10:] pressupunha artigo longo e
        # "Art. 1 X\nArt. 2 ..." vazava o artigo seguinte inteiro.
        inicio = m.end() - m.start()
        prox = re.search(r"(?im)^\s*Art\.?\s*\d+", resto[inicio:])
        texto = resto[:inicio + prox.start()] if prox else resto
    baixado = _data_legada(baixado_bruto)  # S-855
    return {"chave": chave, "titulo": entry["title"],
            "fonte_oficial": _texto_legado(row.url)
            or entry.get("url"),
            "baixado_em": baixado.isoformat() + "Z" if baixado else None,
            "artigo": artigo or None, "texto": texto[:limite],
            "truncado": len(texto) > limite}


FERRAMENTAS = {
    "edital_da_conta": {
        "descricao": "Concurso e edital verticalizado cadastrados na conta (nome, cargo, banca, data e matérias/blocos com tópicos).",
        "schema": {"type": "object", "properties": {}},
        "fn": _ferramenta_edital},
    "progresso_resumo": {
        "descricao": "Progresso do aluno: respostas, acertos e % por disciplina, revisões vencidas e minutos de estudo registrados.",
        "schema": {"type": "object", "properties": {}},
        "fn": _ferramenta_progresso},
    "questoes_buscar": {
        "descricao": "Busca questões do acervo da conta (pessoais e, se o banco base estiver ativado, as da base) por disciplina, assunto ou texto. Gabarito/comentário só com incluir_gabarito=true e só de questão verificada.",
        "schema": {"type": "object", "properties": {
            "disciplina": {"type": "string"}, "assunto": {"type": "string"},
            "texto": {"type": "string"},
            "limite": {"type": "integer", "minimum": 1, "maximum": 30},
            "incluir_gabarito": {"type": "boolean", "default": False}}},
        "fn": _ferramenta_questoes},
    "erros_recentes": {
        "descricao": "Últimas questões erradas pelo aluno, para revisão. Gabarito e comentário só de questão verificada fora de curadoria; nas demais vem aviso de gabarito oculto.",
        "schema": {"type": "object", "properties": {
            "limite": {"type": "integer", "minimum": 1, "maximum": 30}}},
        "fn": _ferramenta_erros},
    "lei_seca_catalogo": {
        "descricao": "Normas da lei seca disponíveis, com a chave de cada uma.",
        "schema": {"type": "object", "properties": {}},
        "fn": _ferramenta_lei_catalogo},
    "lei_seca_ler": {
        "descricao": "Texto oficial guardado de uma norma (inteiro limitado ou só um artigo, ex.: artigo='53').",
        "schema": {"type": "object", "properties": {
            "chave": {"type": "string"}, "artigo": {"type": "string"},
            "limite_caracteres": {"type": "integer", "minimum": 500, "maximum": 30000}},
            "required": ["chave"]},
        "fn": _ferramenta_lei_ler},
}


def _rpc_ok(id_, resultado) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": id_, "result": resultado})


def _rpc_erro(id_, codigo: int, mensagem: str, status: int = 200) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": id_,
                         "error": {"code": codigo, "message": mensagem}},
                        status_code=status)


@router.post("/mcp")
async def mcp_endpoint(request: Request, db: Session = Depends(get_db)):
    corpo = await request.body()
    if len(corpo) > MAX_BODY:
        return _rpc_erro(None, -32600, "Pedido grande demais.", 413)
    try:
        msg = json.loads(corpo or b"{}")
    except Exception:
        return _rpc_erro(None, -32700, "JSON inválido.", 400)
    if not isinstance(msg, dict):
        return _rpc_erro(None, -32600, "Pedido inválido.", 400)
    metodo = msg.get("method") or ""
    id_ = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Autenticação antes de qualquer método (inclusive initialize):
    # sem chave válida da conta, o conector não existe para o cliente.
    chave, user = _auth_chave(request, db)

    # S-068: method nao-string era 500 no startswith.
    if not isinstance(metodo, str):
        return _rpc_erro(id_, -32600, "Pedido inválido.", 400)
    if metodo.startswith("notifications/"):
        return Response(status_code=202)
    if metodo == "initialize":
        pedido = _texto(params.get("protocolVersion")) or PROTOCOLO
        return _rpc_ok(id_, {
            "protocolVersion": pedido if pedido in ("2024-11-05", "2025-03-26", "2025-06-18") else PROTOCOLO,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "editalize", "title": "Editalize", "version": "1.0.0"},
            "instructions": "Ferramentas somente leitura da conta do aluno no Editalize: "
                            "edital, progresso, questões, erros recentes e lei seca oficial. "
                            "Nunca invente gabarito: use o retornado pelas ferramentas."})
    if metodo == "ping":
        return _rpc_ok(id_, {})
    if metodo == "tools/list":
        return _rpc_ok(id_, {"tools": [
            {"name": nome, "description": f["descricao"], "inputSchema": f["schema"],
             "annotations": {"readOnlyHint": True, "destructiveHint": False}}
            for nome, f in FERRAMENTAS.items()]})
    if metodo == "tools/call":
        nome = _texto(params.get("name"))
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        ferramenta = FERRAMENTAS.get(nome)
        if not ferramenta:
            return _rpc_erro(id_, -32602, f"Ferramenta desconhecida: {nome}")
        try:
            resultado = ferramenta["fn"](db, user, args)
            erro = False
        except ValueError as exc:
            resultado, erro = {"erro": str(exc)}, True
        except Exception:
            db.rollback()
            resultado, erro = {"erro": "Falha ao ler os dados agora. Tente de novo."}, True
        try:
            chave.last_used_at = datetime.utcnow()
            db.add(McpAudit(key_id=chave.id, user_id=user.id, ferramenta=nome,
                            resultado="erro" if erro else "ok", ip=_ip(request)))
            db.commit()
        except Exception:
            db.rollback()
        texto = json.dumps(resultado, ensure_ascii=False)
        return _rpc_ok(id_, {"content": [{"type": "text", "text": texto}],
                             "structuredContent": resultado, "isError": erro})
    return _rpc_erro(id_, -32601, f"Método não suportado: {metodo}")


@router.get("/mcp")
def mcp_info():
    """Sem chave, só diz o que é. Nenhum dado sai daqui."""
    return {"servidor": "Editalize MCP", "transporte": "Streamable HTTP (JSON-RPC)",
            "autenticacao": "Authorization: Bearer <chave da conta> "
                            "(gere em Configurações → Integração com IAs)",
            "ferramentas": sorted(FERRAMENTAS)}
