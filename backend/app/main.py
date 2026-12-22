from pathlib import Path
import hashlib
import logging
import os
import shutil
import tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Query, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, cast, Integer
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from datetime import datetime, timedelta
from .models import SourceFile, Question, Attempt, ImportStatus, LegalText, User, LocalClaim, MapaMental, RevisaoEspacada, Simulado, SimuladoQuestao, DestaqueTexto, NotaTopico, ItemRevisao, BancoUsuario, SessaoEstudo, CronogramaProgresso, CronometroEstado, EstadoConta
from .schemas import ImportOut, QuestionOut, AttemptIn, SincronizarIn, SourceOut, StatsOut, SubjectStat, TopicError, ErrorQuestion, Notebook, ErrorsOut, LegalSource, GerarQuestoesIn, GabaritoIn, RegistrarIn, EntrarIn, AuthOut, UsuarioOut, ReivindicarIn, PreferenciasIn, MapaOut, SimuladoIn, SimuladoRespostaIn, RecuperarSenhaIn, RedefinirSenhaIn, AceitarTermosIn, CronogramaIn, CronometroIn, EstadoIn, SessaoEstudoIniciarIn, SessaoEstudoEncerrarIn
# Imports pesados (PyMuPDF/Pillow/OCR) só quando importar arquivo: o login
# e o /health não podem pagar esse custo no cold start do Render.
ALLOWED_SUFFIXES = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".html", ".htm",
                    ".txt", ".md", ".csv", ".tsv", ".text",
                    ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif", ".heic", ".heif"}

def extract_text(*args, **kwargs):
    from .services.ingestion import extract_text as _f
    return _f(*args, **kwargs)

def scanned_pdf_pages(*args, **kwargs):
    from .services.ingestion import scanned_pdf_pages as _f
    return _f(*args, **kwargs)

def extract_questions(*args, **kwargs):
    from .services.pipeline import extract_questions as _f
    return _f(*args, **kwargs)
from .services import lei_seca, ai_extract, questoes_geradas, banco_spider, answer_key, saneamento, curadoria, seed, auth as auth_svc, mapas as mapas_svc, metadados, catalogo, revisao as revisao_svc, cockpit as cockpit_svc, edital_verticalizado as edital_svc, simulado as simulado_svc, leitura_voz, comentarios_oficiais, offline as offline_svc, banco as banco_svc, sessoes_estudo as sessoes_svc, curadoria


_schema_garantido = False
def _garantir_colunas_modelos():
    """Tabela antiga sem coluna do modelo quebra endpoint em produção
    (create_all não adiciona coluna). Garante uma vez por processo."""
    global _schema_garantido
    if _schema_garantido:
        return
    Base.metadata.create_all(bind=engine)
    from sqlalchemy import inspect as _insp2, text as _text2
    _insp2 = _insp2(engine)
    _tabelas = set(_insp2.get_table_names())
    with engine.begin() as _con2:
        for _tabela in Base.metadata.sorted_tables:
            if _tabela.name not in _tabelas:
                continue
            _existentes = {c["name"] for c in _insp2.get_columns(_tabela.name)}
            for _col in _tabela.columns:
                if _col.name in _existentes:
                    continue
                _tipo = _col.type.compile(dialect=engine.dialect)
                _con2.execute(_text2(
                    f'ALTER TABLE "{_tabela.name}" ADD COLUMN "{_col.name}" {_tipo}'))
    _schema_garantido = True

def _manutencao_boot():
    """Manutenção idempotente de subida (tabelas, colunas, seed, backfills).
    Roda em segundo plano: no cold start do Render gratuito, /health e o
    login respondem na hora em vez de esperar dezenas de idas ao Supabase.
    As tabelas já existem em produção; nada aqui apaga dados."""
    Base.metadata.create_all(bind=engine)
    try:
        _garantir_colunas_modelos()
    except Exception:
        logging.exception("Falha ao garantir colunas dos modelos")
    try:
        from .database import SessionLocal as _SL_banco
        with _SL_banco() as _db_banco:
            banco_svc.migrar_legado(_db_banco)
    except Exception:
        logging.exception("Falha na migração do banco por usuário")
    saneamento.garantir_colunas(engine)  # colunas de curadoria (o projeto não usa migrations)
    metadados.garantir_colunas(engine)  # colunas de prova: orgao/cargo/nivel/fonte (idempotente, sem apagar dados)
    offline_svc.garantir_colunas(engine)  # attempts.client_id p/ sincronização offline idempotente
    try:
        # Barra "Comentários": colunas tipo/dados em destaques_texto (idempotente,
        # sem apagar destaques/notas já salvos; antigos viram tipo='destaque').
        from sqlalchemy import inspect as _inspect, text as _text
        _insp = _inspect(engine)
        if "destaques_texto" in _insp.get_table_names():
            _existentes = {c["name"] for c in _insp.get_columns("destaques_texto")}
            with engine.begin() as _con:
                if "tipo" not in _existentes:
                    _con.execute(_text("ALTER TABLE destaques_texto ADD COLUMN tipo VARCHAR(20) DEFAULT 'destaque'"))
                if "dados" not in _existentes:
                    _con.execute(_text("ALTER TABLE destaques_texto ADD COLUMN dados TEXT DEFAULT ''"))
        if "users" in _insp.get_table_names():
            _cols_user = {c["name"] for c in _insp.get_columns("users")}
            if "foto_perfil" not in _cols_user:
                with engine.begin() as _con:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN foto_perfil TEXT DEFAULT ''"))
            # Aceite de termos (idempotente, sem apagar conta existente)
            with engine.begin() as _con:
                # P0.1: contas existentes ficam NÃO verificadas (default falso);
                # o vínculo pelo Google pede a senha atual uma vez.
                if "email_verificado" not in _cols_user:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN email_verificado BOOLEAN DEFAULT FALSE"))
                if "termos_versao" not in _cols_user:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN termos_versao VARCHAR(20) DEFAULT ''"))
                if "termos_aceitos_em" not in _cols_user:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN termos_aceitos_em TIMESTAMP"))
                if "concurso_json" not in _cols_user:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN concurso_json TEXT DEFAULT ''"))
    except Exception:
        logging.exception("Falha ao garantir colunas tipo/dados de destaques_texto")
    if settings.seed_acervo:
        try:
            from .database import SessionLocal as _SessionLocal
            with _SessionLocal() as _db:
                seed.ensure_seed(_db, "local-dev")
        except Exception:
            logging.exception("Falha ao aplicar o seed do acervo auditado")
    try:
        # Backfill conservador de nível/fonte (seed -> medio/material_john;
        # lote-NN -> medio/inedita; resto vazio). Só preenche vazio: rodar em
        # toda subida é seguro e não sobrescreve etiqueta já gravada.
        from .database import SessionLocal as _SessionLocal
        with _SessionLocal() as _db:
            _bf = metadados.backfill(_db, "local-dev")
            if _bf["seed_etiquetadas"] or _bf["lote_etiquetadas"]:
                logging.info("Metadados de prova (backfill): %s", _bf)
    except Exception:
        logging.exception("Falha no backfill de metadados de prova")
    # Classificação NÃO roda no boot (P0 v17.17j): rodar a cada subida
    # sobre todas as contas gravava sem revisão e sobrescrevia o
    # relatório. Só o dono do acervo dispara, via POST autenticado,
    # restrito à base compartilhada; regra ampla vira só sugestão.
    try:
        # Comentários reais das oficiais FCC: atualiza só o explanation das
        # já importadas (progresso intacto). Idempotente a cada subida.
        from .database import SessionLocal as _SessionLocal
        with _SessionLocal() as _db:
            from .models import Question as _Q
            _owners = [o for (o,) in _db.query(_Q.owner_id).filter(_Q.fonte == "oficial_fcc").distinct().all()]
            _co = {"atualizadas": 0}
            for _owner in _owners or ["local-dev"]:
                _r = comentarios_oficiais.aplicar(_db, _owner)
                _co["atualizadas"] += _r.get("atualizadas", 0)
            if _co["atualizadas"]:
                logging.info("Comentários oficiais aplicados: %s", _co)
    except Exception:
        logging.exception("Falha ao aplicar comentários oficiais")

# S-003: documentação interativa desligada por padrão — /docs, /redoc e
# /openapi.json públicos expunham o mapa completo das rotas sem login.
# Só liga com BANCOIQ_DOCS=1 explícito (dev local); produção não define.
_DOCS = os.environ.get("BANCOIQ_DOCS") == "1"
app = FastAPI(
    title="Editalize API",
    version="0.2.0",
    docs_url="/docs" if _DOCS else None,
    redoc_url="/redoc" if _DOCS else None,
    openapi_url="/openapi.json" if _DOCS else None,
)

# API de agentes spider x mengão (v17.16e): tabelas novas aditivas,
# chave só como hash; sem AGENT_KEY_* no ambiente responde 401.
from .agents import router as _agents_router
app.include_router(_agents_router)

# LGPD (item 4): exportar dados da conta + excluir a própria conta.
from .lgpd import router as _lgpd_router
app.include_router(_lgpd_router)

# Conector MCP (v17.21p): chave da conta + ferramentas somente leitura
# (edital/progresso/questões/lei seca) para qualquer IA compatível.
from .mcp_connector import router as _mcp_router
app.include_router(_mcp_router)

# Sobe a manutenção sem travar a abertura (BANCOIQ_BOOT_SYNC=1 força síncrono, p/ testes)
if os.environ.get("BANCOIQ_BOOT_SYNC") == "1":
    _manutencao_boot()
else:
    import threading as _threading
    def _boot_atrasado():
        # Espera as primeiras cargas da tela passarem: manutenção pesada
        # (seed/backfill/comentários) disputando o pool no cold start
        # derrubava /questions e /attempts/resumo com TimeoutError.
        import time as _t; _t.sleep(25); _manutencao_boot()
    _threading.Thread(target=_boot_atrasado, name="boot-manutencao", daemon=True).start()

# Keep-alive: o Render gratuito dorme após ~15 min sem tráfego e o login
# paga o cold start. O próprio servidor se visita a cada 10 min pela URL
# pública para não dormir (750h/mês grátis cobrem um serviço o mês todo).
def _keepalive():
    import time as _time
    import urllib.request as _urlreq
    url = os.environ.get("KEEPALIVE_URL", "https://bancoiq.onrender.com/health")
    while True:
        _time.sleep(600)
        try:
            _urlreq.urlopen(url, timeout=30).read()
        except Exception:
            pass

if os.environ.get("BANCOIQ_KEEPALIVE", "1") == "1":
    import threading as _threading2
    _threading2.Thread(target=_keepalive, name="keepalive", daemon=True).start()

# Registrado ANTES do CORS para o erro 500 sair com os cabeçalhos CORS;
# sem isso o navegador só mostra "não foi possível conectar".
@app.middleware("http")
async def show_errors(request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        logging.exception("Erro em %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Erro no servidor. Tente de novo em instantes; nada foi perdido."}, status_code=500)

# CORS restrito (lote 1): produção sempre liberada; previews só os do
# projeto bancoiq (regex no config) — nunca qualquer *.vercel.app com
# credenciais. CORS_ORIGINS do ambiente soma origens extras (ex.: local).
_origens_cors = sorted({o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()}
                       | {"https://bancoiq.vercel.app", "http://localhost:3000"})
app.add_middleware(CORSMiddleware, allow_origins=_origens_cors, allow_origin_regex=settings.cors_origin_regex, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

@app.get("/health")
def health():
    return {"status": "ok", "service": "dpe-pb-questoes"}


# ------------------------------------------------- leitura em áudio
# Narrador neutro gerado no servidor (voz neural pt-BR), igual em
# qualquer aparelho. Opcional: só sintetiza quando o aluno pede.
from pydantic import BaseModel as _BaseModel

class _LerIn(_BaseModel):
    texto: str

# P0.2: recurso pago/limitado (áudio, IA, download de lei) só com login e
# com teto por usuário — sem isto, qualquer pessoa com a URL da API gasta
# a cota. Tetos generosos p/ o uso real e baixos p/ abuso. Memória do
# processo, mesmo padrão do limite de login; reiniciar zera a janela.
_LIMITES_USO = {"leitura": 120, "gerar_questoes": 30, "mapear_edital": 10}  # por hora, por usuário
_uso_recente: dict[str, list[float]] = {}

def _exigir_login(authorization: str = Header(""), db: Session = Depends(get_db)) -> User:
    h = (authorization or "").strip()
    token = h[7:].strip() if h.lower().startswith("bearer ") else ""
    user = auth_svc.usuario_do_token(db, token) if token else None
    if not user:
        raise HTTPException(401, "Entre para usar este recurso.")
    return user

def _limitar_uso(user: User, recurso: str) -> None:
    import time as _time
    agora = _time.time()
    chave = f"{recurso}|user:{user.id}"
    recentes = [t for t in _uso_recente.get(chave, []) if agora - t < 3600]
    if len(recentes) >= _LIMITES_USO[recurso]:
        _uso_recente[chave] = recentes
        raise HTTPException(429, "Limite de uso deste recurso atingido por agora. "
                                 "Espere um pouco e tente de novo.")
    recentes.append(agora)
    _uso_recente[chave] = recentes

@app.post("/leitura/ler")
async def leitura_ler(data: _LerIn, user: User = Depends(_exigir_login)):
    _limitar_uso(user, "leitura")
    try:
        audio, media = await leitura_voz.ler_texto(data.texto)
    except ValueError:
        raise HTTPException(400, "Texto vazio para leitura.")
    except RuntimeError:
        raise HTTPException(503, "Leitura em áudio indisponível agora. Tente novamente em instantes.")
    return Response(content=audio, media_type=media,
                    headers={"Cache-Control": "public, max-age=86400"})

OWNER = "local-dev"  # acervo base compartilhado (catálogo opcional)

def _owners(db: Session, dono: str) -> list[str]:
    return banco_svc.owners_visiveis(db, dono)

def _admin_emails() -> set[str]:
    """E-mails admin configurados em ADMIN_EMAILS (ambiente do servidor,
    separados por vírgula/espaço). Lido a cada chamada de settings para
    a configuração valer sem código novo; nenhum e-mail fica gravado no
    repositório e nenhuma credencial nova é criada."""
    bruto = getattr(settings, "admin_emails", "") or ""
    return {e.strip().lower() for e in bruto.replace(";", ",").replace(" ", ",").split(",")
            if e.strip()}


def _eh_admin(db: Session, dono: str) -> bool:
    """Dono do acervo base: só ele gerencia (exclui/reprocessa) arquivos
    da base e textos compartilhados; os demais só os próprios.

    Com ADMIN_EMAILS configurado, admin é quem tem conta com e-mail na
    lista (comparação sem caixa; e-mail da conta já é normalizado no
    cadastro, mas não confiamos só nisso). Sem a variável, vale a regra
    antiga — a primeira conta (menor User.id), que é a do John — para a
    troca de configuração nunca trancá-lo fora do próprio acervo. Ao
    configurar ADMIN_EMAILS no servidor, o e-mail dele precisa estar na
    lista, senão o fallback deixa de valer."""
    if not dono.startswith("user:"):
        return False
    try:
        uid = int(dono.split(":", 1)[1])
    except ValueError:
        return False
    emails = _admin_emails()
    if emails:
        user = db.get(User, uid)
        return bool(user and (user.email or "").strip().lower() in emails)
    primeiro = db.query(func.min(User.id)).scalar()
    return primeiro is not None and uid == primeiro

def aluno_id(aluno: str = Query("", max_length=64), authorization: str = Header(""),
             db: Session = Depends(get_db)) -> str:
    """Dono do progresso: logado (Bearer válido) = a conta, em qualquer
    dispositivo; visitante = id aleatório do aparelho em ?aluno=.
    Token presente mas inválido/expirado = 401 (o site pede login de novo,
    em vez de cair silenciosamente no progresso do aparelho)."""
    token = _token_do_header(authorization)
    if token:
        user = auth_svc.usuario_do_token(db, token)
        if not user:
            raise HTTPException(401, "Sua sessão expirou. Entre de novo para continuar.")
        return f"user:{user.id}"
    import re as _re
    if not _re.fullmatch(r"[A-Za-z0-9_-]{8,64}", aluno or ""):
        raise HTTPException(400, "Identificador do aluno ausente. Recarregue a página.")
    return "aluno:" + aluno


def _hash_arquivo(path: Path) -> str:
    """SHA-256 em fluxo: nunca carrega o arquivo inteiro na memória."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for bloco in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


async def _receber_upload(file: UploadFile, limite_mb: int) -> tuple[Path, str, int]:
    """Recebe o upload em fluxo para arquivo temporário, com teto aplicado
    durante a leitura. Antes: file.read() trazia até 40 MB (mapa: 15 MB)
    para a RAM e ainda copiava; no Render gratuito (512 MB) isso somava
    com o resto do processo e disparava o aviso de memória.
    Devolve (caminho_temporário, sha256, tamanho)."""
    limite = limite_mb * 1024 * 1024
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    fd, nome_tmp = tempfile.mkstemp(dir=settings.upload_dir, prefix=".recebendo-")
    h, total = hashlib.sha256(), 0
    try:
        with os.fdopen(fd, "wb") as fh:
            while True:
                bloco = await file.read(1024 * 1024)
                if not bloco:
                    break
                total += len(bloco)
                if total > limite:
                    raise HTTPException(413, f"Arquivo excede {limite_mb} MB.")
                h.update(bloco)
                fh.write(bloco)
    except BaseException:
        Path(nome_tmp).unlink(missing_ok=True)
        raise
    return Path(nome_tmp), h.hexdigest(), total


def _tamanho_texto_extraido(db: Session, file_id: int) -> int:
    """len(extracted_text) calculado no Supabase, sem trazer o texto."""
    return db.query(func.coalesce(func.length(SourceFile.extracted_text), 0)).filter_by(id=file_id).scalar() or 0


# ------------------------------------------------------------ contas e login
# Progresso da conta: attempts.owner_id = "user:<id>". Sem login, continua o
# id local do aparelho ("aluno:<id>"), como antes. Com login (Bearer), o
# progresso é o da conta em qualquer dispositivo.
def _concurso_da_conta(u) -> dict | None:
    import json as _json
    try:
        c = _json.loads(getattr(u, "concurso_json", "") or "")
        return c if isinstance(c, dict) and c.get("nome") else None
    except Exception:
        return None

def _usuario_out(u: User) -> UsuarioOut:
    return UsuarioOut(id=u.id, email=u.email, nome=u.name or "", tema=u.tema or "automatico", criado_em=u.created_at.isoformat() + "Z" if getattr(u, "created_at", None) else None, foto=getattr(u, "foto_perfil", "") or "", termos_versao=getattr(u, "termos_versao", "") or "", termos_aceitos=bool(getattr(u, "termos_aceitos_em", None)), concurso=_concurso_da_conta(u))

def _token_do_header(authorization: str) -> str:
    h = (authorization or "").strip()
    return h[7:].strip() if h.lower().startswith("bearer ") else ""

def usuario_atual(authorization: str = Header(""), db: Session = Depends(get_db)) -> User:
    user = auth_svc.usuario_do_token(db, _token_do_header(authorization))
    if not user:
        raise HTTPException(401, "Sua sessão expirou. Entre de novo para continuar.")
    return user

@app.post("/auth/registrar", response_model=AuthOut)
def registrar(data: RegistrarIn, db: Session = Depends(get_db)):
    email = auth_svc.normalizar_email(data.email)
    if not auth_svc.email_valido(email):
        raise HTTPException(400, "Informe um e-mail válido, por exemplo voce@exemplo.com.")
    if len(data.senha or "") < 8:
        raise HTTPException(400, "A senha precisa ter pelo menos 8 caracteres.")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Este e-mail já tem conta. Toque em Entrar e use sua senha.")
    user = User(email=email, name=(data.nome or "").strip()[:80], password_hash=auth_svc.hash_senha(data.senha),
                termos_versao=auth_svc.TERMOS_VERSAO if data.aceitou_termos else "",
                termos_aceitos_em=datetime.utcnow() if data.aceitou_termos else None)
    db.add(user); db.commit(); db.refresh(user)
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user), expira_em=expira.isoformat())

def _ip_real(request: Request) -> str:
    # Atrás do proxy do Render, o IP real é o ÚLTIMO do X-Forwarded-For
    # (acrescentado pelo proxy); o começo da cadeia pode ser forjado pelo
    # cliente. Sem o header (local), vale o IP direto da conexão. P1.6.
    xff = request.headers.get("x-forwarded-for", "")
    partes = [p.strip() for p in xff.split(",") if p.strip()]
    if partes:
        return partes[-1]
    return request.client.host if request.client else "?"


@app.post("/auth/entrar", response_model=AuthOut)
def entrar(data: EntrarIn, request: Request, db: Session = Depends(get_db)):
    email = auth_svc.normalizar_email(data.email)
    ip = _ip_real(request)
    if auth_svc.login_bloqueado(email, ip):
        raise HTTPException(429, "Muitas tentativas seguidas. Espere alguns minutos e tente de novo.")
    user = db.query(User).filter_by(email=email).first()
    if not auth_svc.conferir_ou_queimar(data.senha or "", user):
        auth_svc.registrar_falha(email, ip)
        raise HTTPException(401, "E-mail ou senha incorretos. Confira e tente de novo.")
    auth_svc.limpar_falhas(email, ip)
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user), expira_em=expira.isoformat())

class _SupabaseGoogleIn(_BaseModel):
    access_token: str
    # Só no vínculo (conta com senha e e-mail ainda não verificado): a senha
    # atual prova que a conta local é da mesma pessoa do Google. P0.1.
    senha_atual: str = ""

@app.post("/auth/supabase-google", response_model=AuthOut)
def entrar_supabase_google(data: _SupabaseGoogleIn, request: Request, db: Session = Depends(get_db)):
    """Login com Google via Supabase Auth.

    O frontend autentica no Supabase (provider Google) e manda o
    access_token; aqui validamos no próprio Supabase e entramos na conta
    Editalize do MESMO e-mail (cria se não existir) — a conta atual do John,
    com todo o progresso, é preservada. Sem SUPABASE_URL/ANON_KEY no
    servidor, responde 501 honesto em vez de fingir que funciona.

    P0.1: exige provider Google e e-mail confirmado no Supabase. Se a conta
    local existe com senha e e-mail NÃO verificado, não entra direto (um
    estranho pode ter cadastrado o e-mail alheio): pede a senha atual uma
    vez para vincular (409 "VINCULAR: ..."); com a senha certa, marca
    verificado e entra na MESMA conta."""
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(501, "Login com Google ainda não ativado no servidor. Use e-mail e senha por enquanto.")
    import httpx as _httpx
    try:
        r = _httpx.get(settings.supabase_url.rstrip("/") + "/auth/v1/user",
                       headers={"apikey": settings.supabase_anon_key,
                                "Authorization": f"Bearer {data.access_token}"}, timeout=15)
    except Exception:
        raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    if r.status_code != 200:
        raise HTTPException(401, "Login com Google inválido ou expirado. Tente de novo.")
    info = r.json() or {}
    email = auth_svc.normalizar_email(info.get("email") or "")
    if not auth_svc.email_valido(email):
        raise HTTPException(401, "A conta Google não informou um e-mail válido.")
    # P0.1: só aceita login que veio mesmo do Google, com e-mail confirmado.
    app_meta = info.get("app_metadata") or {}
    providers = {str(app_meta.get("provider") or "").lower()}
    providers |= {str(i.get("provider") or "").lower()
                  for i in (info.get("identities") or []) if isinstance(i, dict)}
    if "google" not in providers:
        raise HTTPException(401, "Este login não veio do Google. Use o botão Continuar com o Google ou entre com e-mail e senha.")
    if not (info.get("email_confirmed_at") or info.get("confirmed_at")):
        raise HTTPException(401, "O e-mail desta conta Google ainda não foi confirmado. Confirme o e-mail e tente de novo, ou entre com e-mail e senha.")
    meta = info.get("user_metadata") or {}
    nome = str(meta.get("full_name") or meta.get("name") or "").strip()[:80]
    user = db.query(User).filter_by(email=email).first()
    if user is None:
        user = User(email=email, name=nome, email_verificado=True,
                    password_hash=auth_svc.hash_senha(auth_svc.secrets.token_urlsafe(32)))
        db.add(user); db.commit(); db.refresh(user)
    elif not getattr(user, "email_verificado", False):
        # Vínculo: provar a senha atual uma vez; sem isso, nada de entrar.
        # Senha atual errada entra no mesmo freio do login (P1.6); pedir o
        # vínculo sem senha não conta como falha.
        ip = _ip_real(request)
        if data.senha_atual and auth_svc.login_bloqueado(email, ip):
            raise HTTPException(429, "Muitas tentativas seguidas. Espere alguns minutos e tente de novo.")
        if not auth_svc.conferir_senha(data.senha_atual or "", user.password_hash):
            if data.senha_atual:
                auth_svc.registrar_falha(email, ip)
            raise HTTPException(409, "VINCULAR: Já existe uma conta com este e-mail e senha. "
                                     "Para vincular o Google a ela, informe a senha atual da conta uma única vez.")
        auth_svc.limpar_falhas(email, ip)
        user.email_verificado = True
        if nome and not (user.name or "").strip():
            user.name = nome
        db.commit()
    elif nome and not (user.name or "").strip():
        user.name = nome; db.commit()
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user), expira_em=expira.isoformat())

@app.post("/auth/sair")
def sair(authorization: str = Header(""), db: Session = Depends(get_db)):
    auth_svc.revogar_token(db, _token_do_header(authorization))
    return {"ok": True}

@app.post("/auth/recuperar-senha")
def recuperar_senha(data: RecuperarSenhaIn, request: Request, db: Session = Depends(get_db)):
    """Pede o link de redefinição. Resposta SEMPRE genérica (não revela
    se o e-mail tem conta) e o token nunca volta nesta resposta — só
    por e-mail, quando o SMTP está configurado no servidor. Sem SMTP,
    "entrega": "indisponivel" (igual para qualquer e-mail) diz a
    verdade em vez de fingir envio."""
    email = auth_svc.normalizar_email(data.email)
    ip = request.client.host if request.client else "?"
    chave = f"{email}|{ip}"
    configurado = auth_svc.email_configurado()
    if not auth_svc.reset_bloqueado(chave):
        auth_svc.registrar_pedido_reset(chave)
        user = db.query(User).filter_by(email=email).first() \
            if auth_svc.email_valido(email) else None
        if user is not None and configurado:
            token = auth_svc.criar_token_reset(db, user)
            auth_svc.enviar_email_reset(user, token)
    return {"ok": True,
            "entrega": "email" if configurado else "indisponivel",
            "message": ("Se este e-mail tiver conta, enviamos um link para "
                        "redefinir a senha (vale por 1 hora)."
                        if configurado else
                        "A recuperação por e-mail ainda não está configurada "
                        "neste servidor. Fale com o responsável pelo Editalize "
                        "para recuperar o acesso.")}

@app.post("/auth/redefinir-senha")
def redefinir_senha(data: RedefinirSenhaIn, db: Session = Depends(get_db)):
    """Consome o token do e-mail (uso único, 1h) e troca a senha,
    revogando as sessões abertas. Erro genérico para token inválido,
    expirado ou já usado."""
    if len(data.nova_senha or "") < 8:
        raise HTTPException(400, "A senha precisa ter pelo menos 8 caracteres.")
    if not auth_svc.redefinir_senha(db, data.token or "", data.nova_senha):
        raise HTTPException(400, "Link inválido ou expirado. Peça um novo link de recuperação.")
    return {"ok": True, "message": "Senha redefinida. Entre com a nova senha."}

@app.get("/auth/termos")
def termos():
    return {"versao": auth_svc.TERMOS_VERSAO, "texto": auth_svc.TERMOS_TEXTO}

@app.post("/auth/termos/aceitar", response_model=UsuarioOut)
def aceitar_termos(data: AceitarTermosIn, user: User = Depends(usuario_atual),
                   db: Session = Depends(get_db)):
    user.termos_versao = auth_svc.TERMOS_VERSAO
    user.termos_aceitos_em = datetime.utcnow()
    db.commit()
    return user

@app.get("/auth/eu", response_model=UsuarioOut)
def eu(user: User = Depends(usuario_atual)):
    return _usuario_out(user)

@app.put("/auth/preferencias", response_model=UsuarioOut)
def preferencias(data: PreferenciasIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    if data.tema is not None:
        tema = (data.tema or "").strip().lower()
        if tema not in auth_svc.TEMAS:
            raise HTTPException(400, "Tema inválido: use claro, escuro ou automatico.")
        user.tema = tema
    if data.nome is not None:
        user.name = (data.nome or "").strip()[:80]
    if data.foto is not None:
        foto = (data.foto or "").strip()
        if foto:
            if not foto.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
                raise HTTPException(400, "Foto inválida: envie uma imagem JPEG, PNG ou WebP.")
            if len(foto) > 400_000:  # ~300 KB de imagem já redimensionada
                raise HTTPException(400, "Foto muito grande. Escolha uma imagem menor.")
        user.foto_perfil = foto
    if data.concurso is not None:
        import json as _json
        c = data.concurso or {}
        materias = list(dict.fromkeys(
            str(m).strip()[:160] for m in (c.get("materias") or [])
            if str(m).strip()))[:30]
        try:
            horas = float(c.get("horasDia") or 0)
        except (TypeError, ValueError):
            horas = 0
        preset = str(c.get("preset") or "").strip()[:20]
        if preset:
            # Preset/matéria padrão não entra em conta nova: só continua
            # em conta antiga que já o tinha salvo (principal do John).
            atual = _concurso_da_conta(user) or {}
            legado = (getattr(user, "created_at", None) is not None
                      and user.created_at < datetime(2026, 12, 21, 3, 0))
            if not (atual.get("preset") == preset or legado):
                raise HTTPException(400, "Cadastre as matérias do seu edital: conta nova não usa preset.")
        # Edital verticalizado da própria conta: blocos > matérias >
        # tópicos, só o que a pessoa revisou/confirmou. Matérias do
        # cronograma derivam daqui quando os blocos vêm preenchidos.
        blocos = []
        for bloco in (c.get("blocos") or [])[:20]:
            if not isinstance(bloco, dict):
                continue
            materias_bloco = []
            for mat in (bloco.get("materias") or [])[:40]:
                if isinstance(mat, dict):
                    nome_mat = str(mat.get("nome") or "").strip()[:160]
                    topicos = list(dict.fromkeys(
                        str(t).strip()[:160] for t in (mat.get("topicos") or [])
                        if str(t).strip()))[:200]
                else:
                    nome_mat, topicos = str(mat).strip()[:160], []
                if nome_mat and nome_mat not in [m["nome"] for m in materias_bloco]:
                    materias_bloco.append({"nome": nome_mat, "topicos": topicos})
            if materias_bloco:
                blocos.append({"nome": str(bloco.get("nome") or "Edital").strip()[:160] or "Edital",
                               "materias": materias_bloco})
        if blocos:
            materias = list(dict.fromkeys(
                m["nome"] for b in blocos for m in b["materias"]))[:40]
        limpo = {
            "nome": str(c.get("nome") or "").strip()[:80],
            "cargo": str(c.get("cargo") or "").strip()[:80],
            "banca": str(c.get("banca") or "").strip()[:40],
            "dataProva": str(c.get("dataProva") or "").strip()[:10],
            "materias": materias,
            "preset": preset,
            **({"horasDia": min(24.0, horas)} if horas > 0 else {}),
            **({"blocos": blocos} if blocos else {}),
        }
        if not limpo["nome"]:
            raise HTTPException(400, "Informe o nome do concurso.")
        if not materias:
            raise HTTPException(400, "Cadastre pelo menos uma matéria do seu edital.")
        user.concurso_json = _json.dumps(limpo, ensure_ascii=False)
    db.commit()
    return _usuario_out(user)

@app.post("/edital/mapear")
async def edital_mapear(texto: str = Form(""), file: UploadFile | None = File(None),
                        user: User = Depends(usuario_atual)):
    """Mapeia o edital da conta (colar ou anexar) e devolve PRÉVIA
    verticalizada para revisão. Não salva nada: salvar é a confirmação
    explícita da pessoa em PUT /auth/preferencias."""
    _limitar_uso(user, "mapear_edital")
    conteudo = (texto or "").strip()
    if file is not None and (file.filename or ""):
        sufixo = Path(file.filename).suffix.lower()
        if sufixo not in ALLOWED_SUFFIXES:
            raise HTTPException(400, "Formato não aceito. Anexe PDF, Word, ODT, RTF, TXT, HTML ou foto do edital.")
        tmp, _digest, _tam = await _receber_upload(file, 15)
        try:
            caminho = tmp.with_suffix(sufixo)
            tmp.replace(caminho)
            try:
                extraido = await run_in_threadpool(extract_text, caminho, sufixo)
            finally:
                caminho.unlink(missing_ok=True)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Não consegui ler este arquivo. Tente outro formato ou cole o texto do edital.")
        conteudo = (conteudo + "\n\n" + (extraido or "")).strip()
    if len(conteudo) > edital_svc.MAX_CHARS:
        conteudo = conteudo[:edital_svc.MAX_CHARS]
    try:
        return await run_in_threadpool(edital_svc.mapear, conteudo)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

@app.get("/cronograma")
def cronograma_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    import json as _json
    Base.metadata.create_all(bind=engine)
    row = db.query(CronogramaProgresso).filter_by(owner_id=f"user:{user.id}").first()
    try:
        datas = _json.loads(row.datas) if row else []
    except Exception:
        datas = []
    return {"datas": sorted(datas)}

@app.put("/cronograma")
def cronograma_salvar(data: CronogramaIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    """União, nunca apaga: concluir/pular em qualquer aparelho soma."""
    import json as _json, re as _re
    Base.metadata.create_all(bind=engine)
    row = db.query(CronogramaProgresso).filter_by(owner_id=f"user:{user.id}").first()
    atuais = set()
    if row:
        try: atuais = set(_json.loads(row.datas) or [])
        except Exception: atuais = set()
    novas = {d for d in (data.datas or []) if _re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "")}
    todas = sorted(atuais | novas)
    if row:
        row.datas = _json.dumps(todas); row.atualizado_em = datetime.utcnow()
    else:
        db.add(CronogramaProgresso(owner_id=f"user:{user.id}", datas=_json.dumps(todas)))
    db.commit()
    return {"datas": todas}

def _quando_sync(valor) -> int:
    """atualizadoEm do aparelho com teto agora+5min: relógio adiantado ou
    valor absurdo não trava a sincronia para sempre nem estoura o bigint
    do Postgres (500). O 'mais recente vence' continua valendo."""
    import time as _time
    teto = int(_time.time() * 1000) + 5 * 60 * 1000
    try:
        return max(0, min(int(valor or 0), teto))
    except (TypeError, ValueError, OverflowError):
        return 0

@app.get("/cronometro")
def cronometro_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    import json as _json
    Base.metadata.create_all(bind=engine)
    row = db.query(CronometroEstado).filter_by(owner_id=f"user:{user.id}").first()
    if not row:
        return {"estado": None, "atualizadoEm": 0}
    try:
        estado = _json.loads(row.estado_json or "null")
    except Exception:
        estado = None
    return {"estado": estado, "atualizadoEm": int(row.atualizado_em_ms or 0)}

@app.put("/cronometro")
def cronometro_salvar(data: CronometroIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Mais recente vence: escrita velha (outro aparelho atrasado) não
    sobrescreve nem zera o estado novo; devolve o vencedor."""
    import json as _json
    Base.metadata.create_all(bind=engine)
    quando = _quando_sync(data.atualizadoEm)
    estado = data.estado
    if estado is not None:
        bruto = _json.dumps(estado, ensure_ascii=False)
        if len(bruto) > 20000 or estado.get("v") != 1:
            raise HTTPException(400, "Estado do cronômetro inválido.")
    else:
        bruto = "null"
    row = db.query(CronometroEstado).filter_by(owner_id=f"user:{user.id}").first()
    if row and quando < _quando_sync(row.atualizado_em_ms):
        try:
            vencedor = _json.loads(row.estado_json or "null")
        except Exception:
            vencedor = None
        return {"estado": vencedor, "atualizadoEm": _quando_sync(row.atualizado_em_ms), "aceito": False}
    if row:
        row.estado_json = bruto; row.atualizado_em_ms = quando
    else:
        db.add(CronometroEstado(owner_id=f"user:{user.id}", estado_json=bruto, atualizado_em_ms=quando))
    db.commit()
    return {"estado": estado, "atualizadoEm": quando, "aceito": True}


# ------------------------------------------------- estado da conta
# Tudo que o app guarda no aparelho (mural, planejamento, flashcards,
# objetivos, tela/lei/questão em andamento, aparência...) sincroniza
# pela conta: fez no PC, aparece no celular logado. Visitante: local.
_ESTADO_NEGADAS = {"bancoiq_token","bancoiq_usuario","bancoiq_aluno","bancoiq_visitante"}
def _estado_chave_ok(chave: str) -> bool:
    import re as _re
    if chave in _ESTADO_NEGADAS: return False
    if any(chave.startswith(p) for p in ("bancoiq_lei_cache","bancoiq_hoje_cache","bancoiq_residuo","bancoiq_estado_meta","bancoiq_destaques","bancoiq_cronometro_estudos","bancoiq_cronometro_pos")):
        return False
    return bool(_re.fullmatch(r"bancoiq_[a-z0-9_]{1,80}", chave or ""))

@app.get("/estado")
def estado_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    import json as _json
    Base.metadata.create_all(bind=engine)
    itens = {}
    for row in db.query(EstadoConta).filter_by(owner_id=f"user:{user.id}").all():
        try: valor = _json.loads(row.valor_json or "null")
        except Exception: valor = None
        itens[row.chave] = {"valor": valor, "atualizadoEm": _quando_sync(row.atualizado_em_ms)}
    return {"itens": itens}

@app.put("/estado")
def estado_salvar(data: EstadoIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Mais recente vence por chave; escrita velha não sobrescreve."""
    import json as _json
    Base.metadata.create_all(bind=engine)
    if len(data.itens or {}) > 80:
        raise HTTPException(400, "Itens demais numa sincronização.")
    rows = {r.chave: r for r in db.query(EstadoConta).filter_by(owner_id=f"user:{user.id}").all()}
    for chave, item in (data.itens or {}).items():
        if not _estado_chave_ok(chave):
            continue
        bruto = _json.dumps(item.valor, ensure_ascii=False)
        if len(bruto) > 400000:
            raise HTTPException(400, f"Item {chave} grande demais para sincronizar.")
        quando = _quando_sync(item.atualizadoEm)
        row = rows.get(chave)
        if row and quando < _quando_sync(row.atualizado_em_ms):
            continue
        if row:
            row.valor_json = bruto; row.atualizado_em_ms = quando
        else:
            row = EstadoConta(owner_id=f"user:{user.id}", chave=chave, valor_json=bruto, atualizado_em_ms=quando)
            db.add(row); rows[chave] = row
    db.commit()
    return estado_ler(user, db)

@app.post("/auth/reivindicar")
def reivindicar(data: ReivindicarIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Traz o progresso deste aparelho (id local) para a conta, uma única vez
    por aparelho: repetir não duplica e outra conta não consegue roubar."""
    import re as _re
    if not _re.fullmatch(r"[A-Za-z0-9_-]{8,64}", data.aluno or ""):
        raise HTTPException(400, "Identificador do aparelho inválido. Recarregue a página.")
    local = "aluno:" + data.aluno
    claim = db.query(LocalClaim).filter_by(local_id=local).first()
    if claim and claim.user_id != user.id:
        raise HTTPException(409, "O progresso deste aparelho já foi vinculado a outra conta e não pode ser movido.")
    movidas = (db.query(Attempt).filter(Attempt.owner_id == local)
               .update({Attempt.owner_id: f"user:{user.id}"}, synchronize_session=False))
    # Mapas mentais do aparelho acompanham a conta no mesmo gesto. Se a conta
    # já tem o mesmo arquivo (mesmo hash), a cópia do visitante é descartada.
    mapas_movidos = 0
    hashes_conta = {h for (h,) in db.query(MapaMental.sha256)
                    .filter(MapaMental.owner_id == f"user:{user.id}").all()}
    for mapa in db.query(MapaMental).filter(MapaMental.owner_id == local).all():
        if mapa.sha256 in hashes_conta:
            db.delete(mapa)
        else:
            mapa.owner_id = f"user:{user.id}"
            hashes_conta.add(mapa.sha256)
            mapas_movidos += 1
    # Fila de revisão espaçada do aparelho acompanha a conta; se a conta já
    # tem a questão na fila, fica a que vence primeiro (sem duplicar).
    revisao_svc.garantir_fila(db, local)
    fila_conta = {r.question_id: r for r in db.query(RevisaoEspacada)
                  .filter(RevisaoEspacada.owner_id == f"user:{user.id}").all()}
    revisoes_movidas = 0
    for linha in db.query(RevisaoEspacada).filter(RevisaoEspacada.owner_id == local).all():
        existente = fila_conta.get(linha.question_id)
        if existente is None:
            linha.owner_id = f"user:{user.id}"
            fila_conta[linha.question_id] = linha
            revisoes_movidas += 1
        else:
            if not linha.concluida and (existente.concluida or linha.vencimento < existente.vencimento):
                existente.etapa, existente.vencimento = linha.etapa, linha.vencimento
                existente.acertos_seguidos = linha.acertos_seguidos
                existente.concluida = False
            db.delete(linha)
    # Histórico e simulado em andamento do aparelho acompanham a conta.
    simulados_movidos = (db.query(Simulado).filter(Simulado.owner_id == local)
                         .update({Simulado.owner_id: f"user:{user.id}"}, synchronize_session=False))
    # Destaques do marcador de texto acompanham a conta; se a conta já tem
    # o mesmo client_id (já sincronizado logado), a cópia do visitante sai.
    destaques_movidos = 0
    ids_conta = {c for (c,) in db.query(DestaqueTexto.client_id)
                 .filter(DestaqueTexto.owner_id == f"user:{user.id}").all()}
    for destaque in db.query(DestaqueTexto).filter(DestaqueTexto.owner_id == local).all():
        if destaque.client_id in ids_conta:
            db.delete(destaque)
        else:
            destaque.owner_id = f"user:{user.id}"
            ids_conta.add(destaque.client_id)
            destaques_movidos += 1
    # Notas de tópico e cards de revisão (erro/grifo) acompanham a conta;
    # em conflito fica o mais recente / o que vence primeiro, sem duplicar.
    notas_conta = {(n.disciplina, n.topico): n for n in db.query(NotaTopico)
                   .filter(NotaTopico.owner_id == f"user:{user.id}").all()}
    for nota in db.query(NotaTopico).filter(NotaTopico.owner_id == local).all():
        existente = notas_conta.get((nota.disciplina, nota.topico))
        if existente is None:
            nota.owner_id = f"user:{user.id}"
            notas_conta[(nota.disciplina, nota.topico)] = nota
        else:
            if (nota.atualizado_em or nota.criado_em) > (existente.atualizado_em or existente.criado_em):
                existente.texto = nota.texto
                existente.atualizado_em = nota.atualizado_em
            db.delete(nota)
    itens_conta = {(i.tipo, i.ref): i for i in db.query(ItemRevisao)
                   .filter(ItemRevisao.owner_id == f"user:{user.id}").all()}
    for item in db.query(ItemRevisao).filter(ItemRevisao.owner_id == local).all():
        existente = itens_conta.get((item.tipo, item.ref))
        if existente is None:
            item.owner_id = f"user:{user.id}"
            itens_conta[(item.tipo, item.ref)] = item
        else:
            if not item.concluido and (existente.concluido or item.vencimento < existente.vencimento):
                existente.etapa, existente.vencimento = item.etapa, item.vencimento
                existente.concluido = False
            db.delete(item)
    # Banco pessoal do aparelho (arquivos/questões importados como
    # visitante) e ativação do acervo base acompanham a conta.
    db.query(SourceFile).filter(SourceFile.owner_id == local).update(
        {SourceFile.owner_id: f"user:{user.id}"}, synchronize_session=False)
    db.query(Question).filter(Question.owner_id == local).update(
        {Question.owner_id: f"user:{user.id}"}, synchronize_session=False)
    banco_local = db.get(BancoUsuario, local)
    if banco_local is not None and banco_local.base_ativada:
        banco_conta = db.get(BancoUsuario, f"user:{user.id}")
        if banco_conta is None:
            db.add(BancoUsuario(owner_id=f"user:{user.id}", base_ativada=True,
                                ativado_em=datetime.utcnow()))
        else:
            banco_conta.base_ativada = True
    # Sessões de estudo do aparelho acompanham a conta (sem duplicar
    # client_id já presente na conta).
    sessoes_conta = {c for (c,) in db.query(SessaoEstudo.client_id)
                     .filter(SessaoEstudo.owner_id == f"user:{user.id}",
                             SessaoEstudo.client_id.isnot(None)).all()}
    sessoes_movidas = 0
    for sessao in db.query(SessaoEstudo).filter(SessaoEstudo.owner_id == local).all():
        if sessao.client_id and sessao.client_id in sessoes_conta:
            db.delete(sessao)
        else:
            sessao.owner_id = f"user:{user.id}"
            if sessao.client_id:
                sessoes_conta.add(sessao.client_id)
            sessoes_movidas += 1
    if not claim:
        db.add(LocalClaim(local_id=local, user_id=user.id))
    db.commit()
    partes = []
    if movidas:
        partes.append(f"{movidas} respostas")
    if mapas_movidos:
        partes.append(f"{mapas_movidos} mapas mentais")
    return {"movidas": movidas, "mapas_movidos": mapas_movidos, "revisoes_movidas": revisoes_movidas, "simulados_movidos": simulados_movidos, "destaques_movidos": destaques_movidos, "sessoes_movidas": sessoes_movidas,
            "message": (" e ".join(partes) + " deste aparelho agora fazem parte da sua conta."
                        if partes else "Nada novo neste aparelho para trazer para a conta.")}


def _extract(record: SourceFile, permitir_ia: bool = True) -> None:
    """(Re)extrai o texto do arquivo guardado, se ele ainda existir no disco."""
    path = Path(record.stored_path)
    if not path.exists():
        return
    try:
        # se a IA vai ler as páginas escaneadas como imagem, não faz OCR antes (era trabalho em dobro)
        skip_ocr = False
        if permitir_ia and path.suffix.lower() == ".pdf" and ai_extract.available() and (settings.ai_mode or "auto").lower() != "never":
            import fitz
            total = len(fitz.open(path))
            skip_ocr = total > 0 and len(scanned_pdf_pages(path)) >= total / 2  # mesma regra do pipeline
        text = extract_text(path, path.suffix, ocr=not skip_ocr)
        text = text.replace("\x00", "")  # o PostgreSQL recusa o caractere nulo
        record.extracted_text = text
        record.status = ImportStatus.extracted if text.strip() else ImportStatus.needs_review
    except Exception as exc:
        record.extracted_text, record.status = f"[Falha na extração: {exc}]", ImportStatus.failed


def _key_from(record: SourceFile, permitir_ia: bool = True) -> dict[int, str]:
    key = answer_key.extract_key(record.extracted_text or "")
    if permitir_ia and len(key) < 3 and ai_extract.available() and (record.extracted_text or "").strip():
        try:
            key = ai_extract.extract_answer_key(record.extracted_text) or key
        except Exception:
            pass
    return key


def link_answer_file(db: Session, record: SourceFile, permitir_ia: bool = True) -> dict:
    """Arquivo "X_gabarito": guarda e aplica nas questões de "X" (se já estiver no acervo)."""
    base = answer_key.key_base(record.original_name)
    key = _key_from(record, permitir_ia)
    record.status = ImportStatus.completed if key else ImportStatus.needs_review
    targets = [f for f in db.query(SourceFile.id, SourceFile.original_name).filter_by(owner_id=record.owner_id).all()
               if f.id != record.id and answer_key.key_base(f.original_name) is None
               and answer_key.base_name(f.original_name) == base]
    applied, names = 0, []
    for f in targets:
        qs = db.query(Question).filter_by(source_file_id=f.id).filter(Question.arquivada.isnot(True)).all()
        applied += answer_key.apply_key(qs, key)
        saneamento.revalidar(qs)
        names.append(f.original_name)
    db.commit()
    if not key:
        msg = "Não consegui ler respostas neste arquivo de gabarito."
    elif names:
        msg = f"Gabarito com {len(key)} respostas aplicado em {applied} questões de {', '.join(names)}."
    else:
        msg = (f"Gabarito com {len(key)} respostas guardado. Ele será aplicado sozinho quando você enviar "
               f"o arquivo de questões com o mesmo nome (sem “_gabarito”).")
    return {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0, "message": msg, "key_size": len(key)}


def apply_pending_key(db: Session, record: SourceFile, permitir_ia: bool = True) -> int:
    """Arquivo de questões: se o "_gabarito" dele já está no acervo, aplica agora."""
    base = answer_key.base_name(record.original_name)
    for fid, nome in db.query(SourceFile.id, SourceFile.original_name).filter_by(owner_id=record.owner_id).all():
        if fid != record.id and answer_key.key_base(nome) == base:
            key = _key_from(db.get(SourceFile, fid), permitir_ia)
            qs = db.query(Question).filter_by(source_file_id=record.id).filter(Question.arquivada.isnot(True)).all()
            n = answer_key.apply_key(qs, key)
            saneamento.revalidar(qs)
            db.commit()
            return n
    return 0


def _ids_com_historico(db: Session, ids: list[int]) -> set[int]:
    """Quais questões têm histórico do aluno (tentativa, revisão
    espaçada, simulado, item de revisão de erro ou destaque na questão).
    Em lote: reprocessar arquivo grande não pode virar N consultas."""
    if not ids:
        return set()
    com: set[int] = set()
    for modelo in (Attempt, RevisaoEspacada, SimuladoQuestao):
        com.update(qid for (qid,) in db.query(modelo.question_id)
                   .filter(modelo.question_id.in_(ids)).distinct().all())
    refs = {str(i) for i in ids}
    com.update(int(ref) for (ref,) in db.query(ItemRevisao.ref)
               .filter(ItemRevisao.tipo == "erro", ItemRevisao.ref.in_(refs))
               .distinct().all() if ref.isdigit())
    for (scope,) in (db.query(DestaqueTexto.scope)
                     .filter(DestaqueTexto.scope.like("q:%")).distinct().all()):
        partes = (scope or "").split(":")
        if len(partes) >= 2 and partes[1].isdigit() and partes[1] in refs:
            com.add(int(partes[1]))
    return com


def _migrar_historico_questao(db: Session, origem_id: int, destino_id: int) -> None:
    """Transfere TODO o histórico de uma questão para a equivalente que
    fica (nova do reprocesso ou cópia já existente no acervo), sem apagar
    tentativa/revisão/simulado. Colisão de unique usa a mesma regra do
    saneamento (P0.3/P0.4): revisão mantém a etapa maior somando erros e
    só fica concluída se as duas estavam; simulado não duplica a questão
    e preserva a resposta já dada; item de erro idem (etapa maior)."""
    if origem_id == destino_id:
        return
    db.query(Attempt).filter(Attempt.question_id == origem_id).update(
        {Attempt.question_id: destino_id}, synchronize_session=False)
    for rev in db.query(RevisaoEspacada).filter(
            RevisaoEspacada.question_id == origem_id).all():
        outra = (db.query(RevisaoEspacada)
                 .filter_by(owner_id=rev.owner_id, question_id=destino_id).first())
        if outra is None:
            rev.question_id = destino_id
        else:
            if (rev.etapa or 0) > (outra.etapa or 0):
                outra.etapa, outra.vencimento = rev.etapa, rev.vencimento
                outra.acertos_seguidos = rev.acertos_seguidos
            outra.erros = (outra.erros or 0) + (rev.erros or 0)
            outra.concluida = bool(outra.concluida and rev.concluida)
            db.delete(rev)
    for sq in db.query(SimuladoQuestao).filter(
            SimuladoQuestao.question_id == origem_id).all():
        outra_sq = (db.query(SimuladoQuestao)
                    .filter_by(simulado_id=sq.simulado_id,
                               question_id=destino_id).first())
        if outra_sq is None:
            sq.question_id = destino_id
        else:
            if not outra_sq.resposta and sq.resposta:
                outra_sq.resposta, outra_sq.acertou = sq.resposta, sq.acertou
                outra_sq.attempt_id = sq.attempt_id
            outra_sq.marcada_revisar = bool(outra_sq.marcada_revisar
                                            or sq.marcada_revisar)
            db.delete(sq)
    for item in db.query(ItemRevisao).filter(
            ItemRevisao.tipo == "erro", ItemRevisao.ref == str(origem_id)).all():
        outro = (db.query(ItemRevisao)
                 .filter_by(owner_id=item.owner_id, tipo="erro",
                            ref=str(destino_id)).first())
        if outro is None:
            item.ref = str(destino_id)
        else:
            if (item.etapa or 0) > (outro.etapa or 0):
                outro.etapa, outro.vencimento = item.etapa, item.vencimento
            outro.concluido = bool(outro.concluido and item.concluido)
            db.delete(item)
    prefixo = f"q:{origem_id}:"
    for destaque in db.query(DestaqueTexto).filter(
            DestaqueTexto.scope.like(prefixo + "%")).all():
        destaque.scope = f"q:{destino_id}:" + destaque.scope[len(prefixo):]
    db.flush()


def build_questions(db: Session, record: SourceFile, permitir_ia: bool = True) -> dict:
    """(Re)cria as questões de um arquivo: só questões + gabarito, já padronizadas."""
    if answer_key.key_base(record.original_name):
        return link_answer_file(db, record, permitir_ia)
    path = Path(record.stored_path)
    parsed, method, warning = extract_questions(record.extracted_text or "", path if path.exists() else None, path.suffix, permitir_ia=permitir_ia)
    old_ids = [i for (i,) in db.query(Question.id).filter_by(source_file_id=record.id).all()]
    if old_ids and not parsed["found"]:
        # não apaga o que já existia se a nova leitura não encontrou nada
        db.commit()
        return {**parsed, "found": 0, "method": method, "warning": warning or "Mantive as questões que já existiam."}
    # Questões antigas deste arquivo, pela chave do enunciado: é o par
    # (antiga -> nova equivalente ou cópia que já estava no acervo) que
    # recebe o histórico no fim. Sem par, antiga com histórico é
    # arquivada (nunca apagada) e antiga sem histórico é removida.
    old_questions: list[Question] = []
    chave_por_old: dict[int, str] = {}
    old_meta: dict[str, dict] = {}
    if old_ids:
        old_questions = db.query(Question).filter(Question.id.in_(old_ids)).all()
        for oq in old_questions:
            k = curadoria.chave(oq.statement, curadoria.opcoes_de(oq))
            chave_por_old[oq.id] = k
            # etiqueta de prova da questão antiga sobrevive ao reprocessar
            old_meta.setdefault(k, {"banca": oq.exam_board or "", "ano": oq.year,
                                    "orgao": oq.orgao or "", "cargo": oq.cargo or "",
                                    "nivel": oq.nivel or "", "fonte": oq.fonte or ""})
    meta_arquivo = metadados.meta_do_arquivo(record)
    # chaves que já existem no acervo (outros arquivos) para não duplicar
    existentes = {}
    for xid, stmt, oa, ob, oc, od, oe, xgab in (db.query(
            Question.id, Question.statement, Question.option_a, Question.option_b,
            Question.option_c, Question.option_d, Question.option_e, Question.correct_option)
            .filter(Question.owner_id.in_(banco_svc.owners_visiveis(db, record.owner_id)), ~Question.id.in_(old_ids or [0]),
                    Question.arquivada.isnot(True))
            .yield_per(500)):
        existentes[curadoria.chave(stmt, {"A": oa, "B": ob, "C": oc, "D": od, "E": oe})] = (xid, (xgab or "").strip().upper())
    novas: list[tuple[str, Question]] = []
    # chave -> id da questão que fica (nova, resolvida após o flush, ou
    # cópia já existente). É para ela que o histórico da antiga migra.
    destino_por_chave: dict[str, int | Question] = {}
    duplicadas = problemas = 0
    for q in parsed["questions"]:
        saneamento.curar(q, record.extracted_text or "")
        k = curadoria.chave(q["statement"], q["options"])
        if k in existentes or any(k == kk for kk, _ in novas):
            duplicadas += 1
            if k in existentes:
                xid, xgab = existentes[k]
                ngab = (q.get("correct") or "").strip().upper()
                if not (ngab and xgab and ngab != xgab):
                    # cópia que já estava no acervo é o par da antiga:
                    # o histórico migra para ela (colisão de unique é
                    # resolvida na migração, sem apagar nada). Com
                    # gabarito conflitante NÃO mescla (P1.5): a antiga
                    # com histórico fica arquivada e a cópia vai para a
                    # Curadoria, quem decide a letra é o dono.
                    destino_por_chave.setdefault(k, xid)
                if ngab and xgab and ngab != xgab:
                    alvo = db.get(Question, xid)
                    if alvo is not None:
                        motivo = f"gabarito conflitante: acervo {xgab} × importado {ngab}"
                        alvo.needs_review = True
                        if motivo not in (alvo.review_reasons or ""):
                            alvo.review_reasons = "; ".join([x for x in [(alvo.review_reasons or ""), motivo] if x])
                elif ngab and not xgab:
                    alvo = db.get(Question, xid)
                    if alvo is not None and not (alvo.correct_option or "").strip():
                        alvo.correct_option = ngab
                        alvo.answer_verified = True
            continue
        o = q["options"]
        problemas += 1 if q["problems"] else 0
        nq = Question(owner_id=record.owner_id, source_file_id=record.id, source_question_number=str(q["number"]),
            subject=q["subject"], topic=q["topic"], statement=q["statement"],
            option_a=o["A"], option_b=o["B"], option_c=o["C"], option_d=o["D"], option_e=o["E"],
            correct_option=q["correct"], explanation=q["explanation"], legal_basis=q["legal_basis"],
            answer_verified=bool(q["correct"]), needs_review=bool(q["problems"]),
            review_reasons=saneamento.motivos(q), original_subject=q["original_subject"][:160])
        # Metadados de prova: primeiro os da questão antiga equivalente
        # (reprocessar não perde etiqueta), depois os do arquivo por cima
        # apenas onde ainda estiver vazio. Sem metadados, nada muda.
        if k in old_meta:
            metadados.aplicar_na_questao(nq, old_meta[k])
        if metadados.tem_metadados(meta_arquivo):
            metadados.aplicar_na_questao(nq, meta_arquivo, so_vazios=True)
        db.add(nq)
        novas.append((k, nq))
        destino_por_chave.setdefault(k, nq)
    db.flush()
    if old_ids:
        # Reprocessar nunca apaga histórico (P0.3): antiga com par
        # transfere tentativa/revisão/simulado/item/destaque para a que
        # fica e só então sai; antiga sem par e com histórico fica
        # arquivada (fora do acervo resolvível, histórico íntegro);
        # antiga sem par e sem histórico é removida via
        # _delete_questions, que limpa qualquer referência restante.
        destinos = {k: (v.id if isinstance(v, Question) else v)
                    for k, v in destino_por_chave.items()}
        com_historico = _ids_com_historico(db, old_ids)
        apagar: list[int] = []
        for oq in old_questions:
            destino = destinos.get(chave_por_old.get(oq.id, ""))
            if destino and destino != oq.id:
                if oq.id in com_historico:
                    _migrar_historico_questao(db, oq.id, destino)
                if oq.id in _ids_com_historico(db, [oq.id]):
                    oq.arquivada = True  # sobrou referência: arquiva, não apaga
                else:
                    apagar.append(oq.id)
            elif oq.id in com_historico:
                oq.arquivada = True
            else:
                apagar.append(oq.id)
        if apagar:
            _delete_questions(db, apagar)
        db.flush()
    validas = len(novas) - problemas
    pendentes = sum(1 for _, x in novas if not x.correct_option
                    and "alternativas faltando" not in (x.review_reasons or "")
                    and "enunciado" not in (x.review_reasons or ""))
    parsed = {**parsed, "found": validas, "read": len(parsed["questions"]),
              "new": len(novas), "pending_answer": pendentes,
              "with_answer": sum(1 for _, x in novas if x.correct_option and not x.needs_review),
              "duplicates": duplicadas, "problems": problemas}
    record.status = ImportStatus.completed if validas else ImportStatus.needs_review
    db.commit()
    from_key = apply_pending_key(db, record, permitir_ia) if novas else 0
    if from_key:
        # gabarito separado pode liberar questões que estavam aguardando
        qs = db.query(Question).filter_by(source_file_id=record.id).filter(Question.arquivada.isnot(True)).all()
        parsed = {**parsed,
                  "found": sum(1 for x in qs if not x.needs_review),
                  "pending_answer": sum(1 for x in qs if not x.correct_option
                                        and "alternativas faltando" not in (x.review_reasons or "")
                                        and "enunciado" not in (x.review_reasons or "")),
                  "problems": sum(1 for x in qs if x.needs_review),
                  "with_answer": sum(1 for x in qs if x.correct_option and not x.needs_review)}
        warning = (warning + " " if warning else "") + f"Gabarito do arquivo separado aplicado em {from_key} questões."
    return {**parsed, "method": method, "warning": warning}

def summary_message(parsed: dict, text: str = "") -> str:
    if parsed.get("message"):
        return parsed["message"]
    warn = (" " + parsed["warning"]) if parsed.get("warning") else ""
    read = parsed.get("read", parsed["found"])
    if not read:
        if not (text or "").strip() or text.startswith("["):
            base = "Não consegui ler texto neste arquivo (pode ser uma foto/scan muito escura ou protegida)."
        else:
            base = ("Li o arquivo, mas não encontrei questões (enunciado + alternativas, com ou sem "
                    "letras A–E, ou itens Certo/Errado).")
        if not ai_extract.available():
            base += " A leitura por IA está indisponível agora; o leitor automático continua funcionando."
        return base + warn
    partes = [f"Li {read} questões neste arquivo (pelo {parsed.get('method', 'leitor automático')})"]
    partes.append(f"{parsed['found']} novas entraram prontas para resolver")
    if parsed.get("pending_answer"):
        partes.append(f"{parsed['pending_answer']} aguardando gabarito na Curadoria (Meu acervo) — "
                      f"o gabarito não estava no arquivo e eu não invento resposta")
    outros = (parsed.get("problems") or 0) - (parsed.get("pending_answer") or 0)
    if outros > 0:
        partes.append(f"{outros} com problema de enunciado/alternativas, na Curadoria")
    if parsed.get("duplicates"):
        partes.append(f"{parsed['duplicates']} repetidas ignoradas (já estavam no acervo)")
    return ": ".join([partes[0], "; ".join(partes[1:])]) + "." + warn


def _import_out(record: SourceFile, parsed: dict, prefix: str = "") -> ImportOut:
    meta = metadados.meta_do_arquivo(record)
    return ImportOut(
        id=record.id, original_name=record.original_name, status=record.status.value,
        extracted_characters=len(record.extracted_text or ""),
        message=prefix + summary_message(parsed, record.extracted_text),
        questions_created=parsed.get("found", 0), questions_read=parsed.get("read", parsed.get("found", 0)),
        questions_new=parsed.get("new", parsed.get("found", 0)),
        duplicates_ignored=parsed.get("duplicates", 0), pending_answer=parsed.get("pending_answer", 0),
        with_problems=parsed.get("problems", 0), method=parsed.get("method", ""),
        ai_available=ai_extract.available(),
        banca=meta["banca"], ano=meta["ano"], orgao=meta["orgao"], cargo=meta["cargo"],
        nivel=meta["nivel"], fonte=meta["fonte"])

def _backfill_hashes(db: Session, dono: str = OWNER) -> None:
    """Registros antigos sem SHA-256 válido: calcula do arquivo guardado, se ele
    ainda existir no disco. Sem arquivo no disco, o registro fica como está
    (a recusa por duplicado vale para tudo que tem hash, inclusive os novos)."""
    pendentes = [(fid, sha, caminho) for fid, sha, caminho in
                 db.query(SourceFile.id, SourceFile.sha256, SourceFile.stored_path)
                 .filter_by(owner_id=dono).all()
                 if not sha or len(sha) != 64]
    mudou = False
    for fid, _sha, caminho in pendentes:
        p = Path(caminho or "")
        if p.is_file():
            db.query(SourceFile).filter_by(id=fid).update(
                {SourceFile.sha256: _hash_arquivo(p)}, synchronize_session=False)
            mudou = True
    if mudou:
        db.commit()


@app.post("/imports", response_model=ImportOut)
async def import_file(file: UploadFile = File(...),
                      banca: str = Form(""), ano: str = Form(""),
                      orgao: str = Form(""), cargo: str = Form(""),
                      nivel: str = Form(""), fonte: str = Form(""),
                      prova_oficial: bool = Form(False),
                      aluno: str = Query("", max_length=64),
                      authorization: str = Header(""),
                      db: Session = Depends(get_db)):
    dono = aluno_id(aluno, authorization, db)
    # Metadados de prova opcionais (Fase 1): etiquetam todas as questões do
    # arquivo. Sem informar nada, a importação é exatamente como antes.
    # Arquivo "_gabarito" ignora metadados (ele não cria questões).
    try:
        meta = metadados.montar_metadados(banca=banca, ano=ano, orgao=orgao, cargo=cargo,
                                          nivel=nivel, fonte=fonte, prova_oficial=prova_oficial)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    eh_gabarito = bool(answer_key.key_base(file.filename or ""))
    if eh_gabarito:
        meta = metadados.montar_metadados()
    elif not metadados.tem_metadados(meta) and metadados.LOTE_RE.match(file.filename or ""):
        # Mesma regra do backfill: lote-NN é lote de inéditas nível médio.
        meta = metadados.montar_metadados(nivel="medio", fonte="inedita")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Formato não suportado. Envie PDF, Word (DOCX/DOC), ODT, RTF, TXT, HTML ou foto (JPG, PNG, HEIC…).")
    tmp, digest, _tamanho = await _receber_upload(file, settings.max_upload_mb)
    # P0.2: visitante importa com o leitor automático; a IA (cota paga) só
    # entra para quem está logado.
    return await _importar_arquivo(tmp, digest, file.filename or "",
                                   file.content_type or "", meta, db, mover=True, dono=dono,
                                   permitir_ia=dono.startswith("user:"))


async def _importar_arquivo(origem: Path, digest: str, filename: str, content_type: str,
                            meta: dict, db: Session, mover: bool, dono: str = OWNER,
                            permitir_ia: bool = True) -> ImportOut:
    """Núcleo da importação, reusado pelo upload manual e pelo catálogo de
    provas oficiais (busca automática). Mesmas regras nos dois caminhos:
    dedup por SHA-256 do arquivo, recusa de duplicado, metadados, pipeline.
    O arquivo já está em disco (upload em fluxo ou prova preparada): nada
    de bytes inteiros residentes na RAM. mover=True consome o temporário
    do upload; mover=False copia (arquivo preparado do catálogo fica)."""
    suffix = Path(filename or "").suffix.lower()
    if origem.stat().st_size > settings.max_upload_mb * 1024 * 1024:
        if mover:
            origem.unlink(missing_ok=True)
        raise HTTPException(413, f"Arquivo excede {settings.max_upload_mb} MB.")
    safe_name = f"{digest}{suffix}"
    target = Path(settings.upload_dir) / safe_name

    def _guardar() -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        if origem.resolve() == target.resolve():
            return
        if mover:
            os.replace(origem, target)
        else:
            shutil.copyfile(origem, target)

    def _descartar() -> None:
        if mover:
            origem.unlink(missing_ok=True)
    _backfill_hashes(db, dono)
    existing = db.query(SourceFile).filter_by(sha256=digest, owner_id=dono).first()
    if existing:
        have = db.query(func.count(Question.id)).filter_by(source_file_id=existing.id).filter(Question.arquivada.isnot(True)).scalar() or 0
        ja_entrou = have > 0 or (answer_key.key_base(existing.original_name)
                                 and existing.status == ImportStatus.completed)
        if ja_entrou:
            # Mesmo conteúdo já importado com sucesso: recusa sem reprocessar,
            # independente do nome com que o arquivo foi enviado desta vez.
            tipo = "PDF" if suffix == ".pdf" else "arquivo"
            detalhe = (f"Ele foi enviado antes como “{existing.original_name}” e trouxe "
                       f"{have} {'questão' if have == 1 else 'questões'}; nada foi duplicado."
                       if have else
                       f"Ele foi enviado antes como “{existing.original_name}” e o gabarito já foi aplicado; nada foi duplicado.")
            # Reenviar com metadados etiqueta o que já existe (só campos
            # vazios, sem duplicar nem sobrescrever etiqueta anterior) —
            # assim dá para marcar como prova oficial um PDF já importado.
            if metadados.tem_metadados(meta) and have:
                metadados.aplicar_no_arquivo(existing, meta, so_vazios=True)
                for q in db.query(Question).filter_by(source_file_id=existing.id).filter(Question.arquivada.isnot(True)).all():
                    metadados.aplicar_na_questao(q, meta, so_vazios=True)
                db.commit()
                detalhe += " Os metadados informados foram aplicados às questões já existentes (onde ainda não havia etiqueta)."
            meta_existente = metadados.meta_do_arquivo(existing)
            _descartar()
            return ImportOut(id=existing.id, original_name=existing.original_name,
                             status=existing.status.value,
                             extracted_characters=_tamanho_texto_extraido(db, existing.id),
                             message=f"Este {tipo} já consta na base de questões. {detalhe}",
                             questions_created=0, questions_read=have, questions_new=0,
                             duplicates_ignored=have, ai_available=ai_extract.available(),
                             duplicado=True, questoes_existentes=have,
                             banca=meta_existente["banca"], ano=meta_existente["ano"],
                             orgao=meta_existente["orgao"], cargo=meta_existente["cargo"],
                             nivel=meta_existente["nivel"], fonte=meta_existente["fonte"])
        # Importação anterior não trouxe questão nenhuma: pode reenviar/reprocessar.
        _guardar()
        existing.stored_path = str(target)
        if metadados.tem_metadados(meta):
            metadados.aplicar_no_arquivo(existing, meta)
        await run_in_threadpool(_extract, existing, permitir_ia)  # antes travava o servidor inteiro durante a leitura
        db.commit()
        parsed = await run_in_threadpool(build_questions, db, existing, permitir_ia)
        return _import_out(existing, parsed, prefix="Este arquivo já tinha sido enviado, mas não tinha entrado no acervo; ele foi lido de novo. ")
    _guardar()
    record = SourceFile(owner_id=dono, original_name=filename or safe_name, stored_path=str(target), mime_type=content_type or "application/octet-stream", sha256=digest, extracted_text="", status=ImportStatus.uploaded)
    if metadados.tem_metadados(meta):
        metadados.aplicar_no_arquivo(record, meta)
    await run_in_threadpool(_extract, record, permitir_ia)
    db.add(record); db.commit(); db.refresh(record)
    parsed = await run_in_threadpool(build_questions, db, record, permitir_ia)
    return _import_out(record, parsed)

@app.get("/imports/status")
def imports_status():
    """A tela Importar usa isto para dizer, em linguagem simples, se a leitura por IA está ligada."""
    provider = ai_extract.provider()
    return {
        "ai_available": bool(provider),
        "ai_provider": {"gemini": "Gemini (Google)", "anthropic": "Claude (Anthropic)"}.get(provider, ""),
        "ai_mode": (settings.ai_mode or "auto").lower(),
        "message": ("Leitura por IA ligada: ela entra quando o leitor automático não dá conta do layout."
                    if provider else
                    "Leitura por IA indisponível agora. O leitor automático continua funcionando e já lê a maioria dos arquivos."),
    }


@app.get("/imports", response_model=list[SourceOut])
def list_imports(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    owners = _owners(db, aluno)
    counts = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), Question.needs_review.isnot(True), Question.arquivada.isnot(True)).group_by(Question.source_file_id).all())
    probs = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), Question.needs_review.is_(True), Question.arquivada.isnot(True)).group_by(Question.source_file_id).all())
    no_ans = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), Question.correct_option.is_(None), Question.arquivada.isnot(True)).group_by(Question.source_file_id).all())
    # Só as colunas da listagem + tamanho do texto calculado no banco:
    # carregar extracted_text de todos os arquivos era pico de RAM à toa.
    files = (db.query(SourceFile.id, SourceFile.original_name, SourceFile.status,
                      func.coalesce(func.length(SourceFile.extracted_text), 0).label("chars"),
                      SourceFile.created_at, SourceFile.banca, SourceFile.ano,
                      SourceFile.orgao, SourceFile.cargo, SourceFile.nivel,
                      SourceFile.fonte, SourceFile.prova_oficial)
             .filter(SourceFile.owner_id.in_(owners)).order_by(SourceFile.id.desc()).all())
    return [SourceOut(id=f.id, original_name=f.original_name, status=f.status.value, extracted_characters=f.chars, questions=counts.get(f.id, 0), without_answer=no_ans.get(f.id, 0), with_problems=probs.get(f.id, 0), created_at=f.created_at.isoformat(),
                      banca=f.banca or "", ano=f.ano, orgao=f.orgao or "", cargo=f.cargo or "",
                      nivel=f.nivel or "", fonte=f.fonte or "", prova_oficial=bool(f.prova_oficial)) for f in files]


# --------------------------------------- catálogo de provas oficiais FCC
# Busca e importação sob demanda dentro da aba Provas anteriores: o John
# pesquisa, toca em "Importar prova" e o servidor busca a prova na fonte
# oficial (allowlist), lê e incorpora ao acervo sozinho. Ver
# services/catalogo.py para o desenho e os limites honestos.

def _prova_no_acervo(db: Session, prova: dict, dono: str = OWNER) -> int:
    """Questões desta prova já no acervo (0 = ainda não importada).

    Reconhece tanto a importação pelo catálogo/manual do arquivo preparado
    (mesmo nome) quanto questões oficiais já etiquetadas com o mesmo
    órgão+cargo+ano — assim o selo "já no acervo" vale nos dois caminhos.
    """
    por_nome = (db.query(func.count(Question.id))
                .join(SourceFile, Question.source_file_id == SourceFile.id)
                .filter(Question.owner_id.in_(_owners(db, dono)), Question.arquivada.isnot(True),
                        SourceFile.original_name == prova.get("arquivo_preparado", ""))
                .scalar() or 0)
    if por_nome:
        return por_nome
    return (db.query(func.count(Question.id))
            .filter(Question.owner_id.in_(_owners(db, dono)), Question.fonte == "oficial_fcc", Question.arquivada.isnot(True),
                    Question.orgao == prova.get("orgao", ""),
                    Question.cargo == prova.get("cargo", ""),
                    Question.year == prova.get("ano"))
            .scalar() or 0)


@app.get("/provas/catalogo")
def provas_catalogo(q: str = Query("", max_length=120),
                    nivel: str = Query("", max_length=20),
                    ano: str = Query("", max_length=4),
                    aluno: str = Depends(aluno_id),
                    db: Session = Depends(get_db)):
    try:
        nivel_norm = metadados.normalizar_nivel(nivel) if nivel else ""
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    provas = catalogo.filtrar(catalogo.carregar_catalogo(), q=q, nivel=nivel_norm, ano=ano)
    # 2 consultas agrupadas no lugar de até 46 (2 por prova): com o pool
    # apertado, o N+1 estourava os 30s do cliente (fiscalização 14:18).
    donos = _owners(db, aluno)
    por_arquivo = dict(
        db.query(SourceFile.original_name, func.count(Question.id))
        .join(Question, Question.source_file_id == SourceFile.id)
        .filter(Question.owner_id.in_(donos), Question.arquivada.isnot(True))
        .group_by(SourceFile.original_name).all())
    por_orgao = {
        (orgao or "", cargo or "", ano_q): n
        for orgao, cargo, ano_q, n in
        db.query(Question.orgao, Question.cargo, Question.year,
                 func.count(Question.id))
        .filter(Question.owner_id.in_(donos),
                Question.fonte == "oficial_fcc", Question.arquivada.isnot(True))
        .group_by(Question.orgao, Question.cargo, Question.year).all()}
    itens = []
    for p in provas:
        no_acervo = (por_arquivo.get(p.get("arquivo_preparado", ""), 0)
                     or por_orgao.get((p.get("orgao", ""), p.get("cargo", ""),
                                       p.get("ano")), 0))
        itens.append({**p, "ja_no_acervo": no_acervo > 0, "questoes_no_acervo": no_acervo})
    todas = catalogo.carregar_catalogo()
    return {
        "total": len(itens),
        "anos": sorted({p["ano"] for p in todas}, reverse=True),
        "niveis": {
            "medio": sum(1 for p in todas if p.get("nivel") == "medio"),
            "superior": sum(1 for p in todas if p.get("nivel") == "superior"),
        },
        "provas": itens,
    }


@app.post("/provas/catalogo/{prova_id}/importar", response_model=ImportOut)
async def importar_prova_catalogo(prova_id: str, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    prova = catalogo.buscar_prova(prova_id)
    if not prova:
        raise HTTPException(404, "Prova não encontrada no catálogo. Atualize a lista e tente de novo.")
    ja = _prova_no_acervo(db, prova, aluno)
    if ja:
        raise HTTPException(409, f"Esta prova já consta na base de questões "
                                 f"({ja} questões de {prova['orgao']} {prova['ano']} no acervo); nada foi duplicado.")
    # 1) Busca ao vivo na fonte oficial (allowlist): confirma que prova e
    # gabarito oficiais estão no ar. Se falhar, nada é importado.
    try:
        baixado = await run_in_threadpool(catalogo.baixar_oficial, prova)
    except catalogo.DownloadOficialError as exc:
        raise HTTPException(502, str(exc))
    # 2) Incorpora a versão preparada da mesma prova oficial (só questões do
    # edital, gabarito oficial vinculado), pelo mesmo pipeline do upload.
    caminho = catalogo.arquivo_preparado(prova)
    if not caminho.is_file():
        raise HTTPException(500, "O arquivo preparado desta prova não está no servidor. "
                                 "Avise para o catálogo ser corrigido; nada foi importado.")
    meta = metadados.montar_metadados(
        banca=prova.get("banca", "FCC"), ano=prova.get("ano"), orgao=prova.get("orgao", ""),
        cargo=prova.get("cargo", ""), nivel=prova.get("nivel", ""),
        fonte="oficial_fcc", prova_oficial=True)
    resultado = await _importar_arquivo(caminho, _hash_arquivo(caminho), caminho.name,
                                        "text/plain" if caminho.suffix.lower() == ".txt" else "application/pdf",
                                        meta, db, mover=False, dono=aluno,
                                        permitir_ia=aluno.startswith("user:"))
    if resultado.duplicado:
        raise HTTPException(409, resultado.message)
    try:
        comentarios_oficiais.aplicar(db, aluno)
    except Exception:
        logging.exception("Falha ao aplicar comentários oficiais após importar prova")
    resultado.message = (
        f"Prova oficial buscada na FCC ({baixado['prova_bytes'] // 1024} KB) e incorporada ao acervo. "
        + resultado.message)
    return resultado


def _delete_questions(db: Session, ids: list[int]) -> int:
    """Apaga questões e as respostas registradas nelas (para o desempenho não ficar com 'fantasmas')."""
    if not ids:
        return 0
    db.query(Attempt).filter(Attempt.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(RevisaoEspacada).filter(RevisaoEspacada.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(SimuladoQuestao).filter(SimuladoQuestao.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(Question).filter(Question.id.in_(ids)).delete(synchronize_session=False)
    return len(ids)


def _arquivo_gerenciavel(db: Session, file_id: int, dono: str) -> SourceFile:
    f = db.query(SourceFile).filter_by(id=file_id).first()
    if not f or (f.owner_id != dono and not (f.owner_id == OWNER and _eh_admin(db, dono))):
        raise HTTPException(404, "Arquivo não encontrado no seu banco.")
    return f

@app.delete("/imports/{file_id}")
def delete_import(file_id: int, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Exclui o arquivo do seu banco junto com todas as questões dele."""
    f = _arquivo_gerenciavel(db, file_id, aluno)
    ids = [i for (i,) in db.query(Question.id).filter_by(source_file_id=f.id).all()]
    n = _delete_questions(db, ids)
    try:
        Path(f.stored_path).unlink(missing_ok=True)
    except Exception:
        pass
    name = f.original_name
    db.delete(f)
    db.commit()
    return {"deleted_questions": n, "message": f"“{name}” excluído do acervo ({n} questões removidas)."}


@app.delete("/imports/{file_id}/sem-gabarito")
def delete_unanswered(file_id: int, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Mantém o arquivo e apaga só as questões dele que vieram sem gabarito."""
    f = _arquivo_gerenciavel(db, file_id, aluno)
    ids = [i for (i,) in db.query(Question.id).filter(Question.source_file_id == f.id, Question.correct_option.is_(None), Question.arquivada.isnot(True)).all()]
    n = _delete_questions(db, ids)
    left = db.query(func.count(Question.id)).filter_by(source_file_id=f.id).filter(Question.arquivada.isnot(True)).scalar() or 0
    if left == 0:
        f.status = ImportStatus.needs_review
    db.commit()
    return {"deleted_questions": n, "message": f"{n} questões sem gabarito removidas de “{f.original_name}” ({left} continuam no acervo)."}

@app.post("/imports/{file_id}/parse", response_model=ImportOut)
def reparse(file_id: int, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    f = _arquivo_gerenciavel(db, file_id, aluno)
    permitir_ia = aluno.startswith("user:")  # P0.2: IA só logado
    _extract(f, permitir_ia)  # usa o leitor de texto mais novo, se o arquivo ainda estiver no servidor
    parsed = build_questions(db, f, permitir_ia)  # num "_gabarito", reaplica o gabarito
    return _import_out(f, parsed)

@app.get("/imports/{file_id}/preview")
def preview(file_id: int, start: int = 0, chars: int = 3000, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    f = db.query(SourceFile).filter(SourceFile.id == file_id, SourceFile.owner_id.in_(_owners(db, aluno))).first()
    if not f:
        raise HTTPException(404, "Arquivo não encontrado no seu banco.")
    total, trecho = (db.query(func.coalesce(func.length(SourceFile.extracted_text), 0),
                              func.substring(SourceFile.extracted_text, start + 1, min(chars, 20000)))
                     .filter_by(id=f.id).one())
    return {"total_characters": total or 0, "text": trecho or ""}



@app.get("/attempts/resumo")
def resumo_tentativas(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Ids respondidos e ids cuja última tentativa foi erro (modos só-erros / só-não-respondidas)."""
    rows = (db.query(Attempt.question_id, Attempt.is_correct)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None))
            .order_by(Attempt.id.asc()).all())
    last: dict[int, bool] = {}
    for qid, ok in rows:
        last[qid] = bool(ok)
    return {"answered_ids": sorted(last), "error_ids": sorted(q for q, ok in last.items() if not ok)}


@app.delete("/attempts")
def limpar_progresso(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    n = db.query(Attempt).filter(Attempt.owner_id == aluno).delete(synchronize_session=False)
    db.query(RevisaoEspacada).filter(RevisaoEspacada.owner_id == aluno).delete(synchronize_session=False)
    db.query(ItemRevisao).filter(ItemRevisao.owner_id == aluno).delete(synchronize_session=False)
    ids_sim = [i for (i,) in db.query(Simulado.id).filter(Simulado.owner_id == aluno).all()]
    if ids_sim:
        db.query(SimuladoQuestao).filter(SimuladoQuestao.simulado_id.in_(ids_sim)).delete(synchronize_session=False)
        db.query(Simulado).filter(Simulado.id.in_(ids_sim)).delete(synchronize_session=False)
    db.commit()
    return {"removidas": n, "simulados_removidos": len(ids_sim)}


# ------------------------------------------------------------ mapas mentais
# Biblioteca pessoal no Acervo, separada do importador de questões: imagem ou
# PDF guardado em bytes no banco (disco do Render é efêmero). Dono no mesmo
# padrão do progresso: logado = conta em qualquer dispositivo; visitante =
# só neste aparelho, e os mapas são reivindicados ao entrar/criar conta.
def _mapa_out(m: MapaMental, duplicado: bool = False, message: str = "") -> MapaOut:
    return MapaOut(id=m.id, titulo=m.titulo or "", disciplina=m.disciplina or "",
                   nome_original=m.nome_original or "", content_type=m.content_type or "",
                   tamanho=m.tamanho or 0,
                   criado_em=m.criado_em.isoformat() if m.criado_em else "",
                   duplicado=duplicado, message=message)


@app.post("/mapas", response_model=MapaOut)
async def enviar_mapa(file: UploadFile = File(...), titulo: str = Form(""),
                      disciplina: str = Form(""),
                      aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # Fluxo com teto durante a leitura (antes: até 15 MB inteiros na RAM
    # antes de conferir o limite). Os bytes finais vão para o Supabase,
    # como sempre — uma única cópia, sem duplicar no caminho.
    limite = mapas_svc.MAX_MAPA_MB * 1024 * 1024
    pedacos, total = [], 0
    while True:
        bloco = await file.read(1024 * 1024)
        if not bloco:
            break
        total += len(bloco)
        if total > limite:
            raise HTTPException(413, f"Este mapa passou de {mapas_svc.MAX_MAPA_MB} MB e o limite é "
                                     f"{mapas_svc.MAX_MAPA_MB} MB por mapa. Comprima a imagem ou o PDF e envie de novo.")
        pedacos.append(bloco)
    content = b"".join(pedacos)
    del pedacos
    if not content:
        raise HTTPException(400, "O arquivo veio vazio. Escolha a imagem ou o PDF do mapa e tente de novo.")
    tipo = mapas_svc.detectar_tipo(content)
    if not tipo:
        raise HTTPException(415, f"Não reconheci este arquivo como {mapas_svc.FORMATOS_TEXTO}. "
                                 "Confira se é mesmo a imagem/PDF do mapa mental e tente de novo.")
    digest = hashlib.sha256(content).hexdigest()
    existente = db.query(MapaMental).filter_by(owner_id=aluno, sha256=digest).first()
    if existente:
        return _mapa_out(existente, duplicado=True,
                         message=f"Este mapa já consta no seu acervo. Ele foi enviado antes como "
                                 f"“{existente.titulo or existente.nome_original}”; nada foi duplicado.")
    nome = (file.filename or "mapa").strip()[:255]
    titulo_limpo = (titulo or "").strip()[:160] or Path(nome).stem.replace("_", " ").replace("-", " ").strip()[:160] or "Mapa mental"
    disciplina_limpa = (disciplina or "").strip()[:120]
    if disciplina_limpa and disciplina_limpa not in curadoria.EDITAL:
        disciplina_limpa = ""  # disciplina é opcional; fora do edital, guarda sem disciplina
    mapa = MapaMental(owner_id=aluno, titulo=titulo_limpo, disciplina=disciplina_limpa,
                      nome_original=nome, content_type=tipo, tamanho=len(content),
                      sha256=digest, dados=content)
    db.add(mapa); db.commit(); db.refresh(mapa)
    return _mapa_out(mapa, message=f"Mapa “{titulo_limpo}” guardado no seu acervo ({mapas_svc.rotulo(tipo)}).")


@app.get("/mapas", response_model=list[MapaOut])
def listar_mapas(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    mapas = (db.query(MapaMental).filter(MapaMental.owner_id == aluno)
             .order_by(MapaMental.id.desc()).all())
    return [_mapa_out(m) for m in mapas]


@app.get("/mapas/{mapa_id}/arquivo")
def arquivo_mapa(mapa_id: int, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    mapa = db.query(MapaMental).filter_by(id=mapa_id, owner_id=aluno).first()
    if not mapa:
        raise HTTPException(404, "Mapa não encontrado no seu acervo.")
    nome_seguro = "".join(c for c in (mapa.nome_original or "mapa") if c not in '"\\/\r\n')[:120] or "mapa"
    headers = {
        "Content-Disposition": f'inline; filename="{nome_seguro}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=3600",
    }
    if mapa.content_type == "image/svg+xml":
        # SVG pode conter script: sandbox impede execução no domínio do site
        headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    # Fluxo em pedaços direto do Supabase: antes os até 15 MB do mapa
    # eram carregados inteiros na RAM do Render a cada visualização.
    from .database import SessionLocal as _SessionLocal
    mapa_id_local, tamanho_total = mapa.id, mapa.tamanho or 0
    headers["Content-Length"] = str(tamanho_total)

    def _pedacos():
        with _SessionLocal() as sessao:
            pos = 1  # substring é 1-indexado (Postgres e SQLite)
            while True:
                trecho = (sessao.query(func.substring(MapaMental.dados, pos, 256 * 1024))
                          .filter_by(id=mapa_id_local).scalar())
                if not trecho:
                    break
                yield bytes(trecho)
                pos += len(trecho)
                if len(trecho) < 256 * 1024:
                    break

    return StreamingResponse(_pedacos(), media_type=mapa.content_type, headers=headers)


@app.delete("/mapas/{mapa_id}")
def excluir_mapa(mapa_id: int, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    mapa = db.query(MapaMental).filter_by(id=mapa_id, owner_id=aluno).first()
    if not mapa:
        raise HTTPException(404, "Mapa não encontrado no seu acervo.")
    titulo = mapa.titulo or mapa.nome_original
    db.delete(mapa); db.commit()
    return {"ok": True, "message": f"Mapa “{titulo}” excluído do seu acervo."}


# ------------------------------------------------ marcador de texto (destaques)
# Sincronização local-first: o aparelho guarda tudo e envia os alterados;
# (owner_id, client_id) único = reenviar nunca duplica. Logado, os
# destaques são da conta e aparecem em qualquer aparelho.
_CORES_DESTAQUE = {"amarelo", "verde", "rosa", "azul", "laranja", "roxo", "vermelho", "turquesa"}
_TIPOS_ANOTACAO = {"destaque", "sublinhado", "tachado", "ondulado",
                   "nota", "caixa", "balao", "desenho", "area"}

class _DestaqueIn(_BaseModel):
    client_id: str
    grupo: str = ""
    scope: str
    rotulo: str = ""
    inicio: int = 0
    fim: int = 0
    cor: str = "amarelo"
    texto: str = ""
    contexto_antes: str = ""
    contexto_depois: str = ""
    nota: str = ""
    tipo: str = "destaque"  # barra "Comentários"; antigo sem tipo = destaque
    dados: str = ""  # JSON livre (geometria); teto validado no sync
    atualizado_em: str = ""  # ISO do aparelho; o mais novo vence

class _DestaquesSyncIn(_BaseModel):
    itens: list[_DestaqueIn] = []
    removidos: list[str] = []

def _destaque_out(d: DestaqueTexto) -> dict:
    return {"client_id": d.client_id, "grupo": d.grupo or d.client_id, "scope": d.scope,
            "rotulo": d.rotulo or "", "inicio": d.inicio, "fim": d.fim, "cor": d.cor,
            "texto": d.texto or "", "contexto_antes": d.contexto_antes or "",
            "contexto_depois": d.contexto_depois or "", "nota": d.nota or "",
            "tipo": getattr(d, "tipo", None) or "destaque",
            "dados": getattr(d, "dados", None) or "",
            "atualizado_em": (d.atualizado_em or d.criado_em).isoformat() + "Z"}

@app.get("/destaques")
def listar_destaques(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    linhas = (db.query(DestaqueTexto).filter(DestaqueTexto.owner_id == aluno)
              .order_by(DestaqueTexto.scope, DestaqueTexto.inicio).limit(5000).all())
    return {"itens": [_destaque_out(d) for d in linhas]}

@app.put("/destaques/sincronizar")
def sincronizar_destaques(data: _DestaquesSyncIn, aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    if len(data.itens) > 2000 or len(data.removidos) > 2000:
        raise HTTPException(413, "Destaques demais de uma vez. Sincronize em partes.")
    salvos = removidos = 0
    for client_id in data.removidos:
        removidos += (db.query(DestaqueTexto)
                      .filter(DestaqueTexto.owner_id == aluno,
                              DestaqueTexto.client_id == str(client_id)[:80])
                      .delete(synchronize_session=False))
    for item in data.itens:
        client_id = (item.client_id or "").strip()[:80]
        scope = (item.scope or "").strip()[:160]
        texto = (item.texto or "")[:4000]
        dados = item.dados or ""
        if (not client_id or not scope or not texto or item.fim <= item.inicio
                or item.inicio < 0 or len(dados) > 80000):
            continue  # dados gigante não entra truncado (corromperia o desenho)
        try:
            bruto = datetime.fromisoformat((item.atualizado_em or "").replace("Z", "+00:00"))
            # Converte para UTC de verdade: só apagar o fuso gravava
            # 22:00-03:00 como 22:00Z (3h no futuro) e travava o sync.
            if bruto.tzinfo is not None:
                from datetime import timezone as _tz
                bruto = bruto.astimezone(_tz.utc).replace(tzinfo=None)
            atualizado = min(bruto, datetime.utcnow() + timedelta(minutes=5))
        except ValueError:
            atualizado = datetime.utcnow()
        existente = (db.query(DestaqueTexto)
                     .filter_by(owner_id=aluno, client_id=client_id).first())
        if existente and existente.atualizado_em and min(existente.atualizado_em, datetime.utcnow() + timedelta(minutes=5)) > atualizado:
            continue  # versão do servidor é mais nova; não regride
        campos = dict(grupo=(item.grupo or client_id)[:80], scope=scope,
                      rotulo=(item.rotulo or "")[:200], inicio=item.inicio, fim=item.fim,
                      cor=item.cor if item.cor in _CORES_DESTAQUE else "amarelo",
                      texto=texto, contexto_antes=(item.contexto_antes or "")[:80],
                      contexto_depois=(item.contexto_depois or "")[:80],
                      nota=(item.nota or "")[:2000],
                      tipo=item.tipo if item.tipo in _TIPOS_ANOTACAO else "destaque",
                      dados=dados, atualizado_em=atualizado)
        if existente:
            for campo, valor in campos.items():
                setattr(existente, campo, valor)
        else:
            db.add(DestaqueTexto(owner_id=aluno, client_id=client_id, **campos))
        salvos += 1
    db.commit()
    return {"ok": True, "salvos": salvos, "removidos": removidos}


@app.get("/revisao/hoje")
def revisao_hoje(preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Revisão espaçada do dono: vencidas para revisar hoje (1/3/7/15 dias),
    total na fila e próxima data. Questões erradas antes desta versão entram
    na fila automaticamente pela última tentativa."""
    return revisao_svc.fila(db, aluno, preset=cockpit_svc.preset_efetivo(db, aluno, preset))


@app.get("/stats/assuntos")
def stats_assuntos(fonte: str = Query(""), nivel: str = Query(""),
                   preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Desempenho por disciplina e assunto, mais fracos primeiro (assuntos
    com menos de 5 tentativas marcados como poucos dados). Filtros opcionais
    fonte=oficial_fcc|inedita|material_john e nivel=medio|superior."""
    fonte = (fonte or "").strip().lower()
    nivel = (nivel or "").strip().lower()
    if fonte and fonte not in ("oficial_fcc", "inedita", "material_john"):
        raise HTTPException(400, "Fonte inválida: use oficial_fcc, inedita ou material_john.")
    if nivel and nivel not in ("medio", "superior"):
        raise HTTPException(400, "Nível inválido: use medio ou superior.")
    return revisao_svc.estatisticas_assuntos(db, aluno, fonte=fonte, nivel=nivel,
                                             preset=cockpit_svc.preset_efetivo(db, aluno, preset))


# ------------------------------------------- cockpit / Hoje / busca global
# Estrutura por tópico do edital: score explicável de dados reais, fila
# do dia dentro das 3h, nota por tópico, card de revisão de erro/grifo
# e busca em lei, anotações, questões, mapas e tópicos.
@app.get("/hoje")
def tela_hoje(tz_offset_minutos: int = Query(-180, ge=-720, le=840),
              disciplina: str = Query("", max_length=120),
              preset: str = Query("", max_length=20),
              aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # P1.7: "hoje" é o dia do aluno (America/Fortaleza = -180), não o UTC
    # do servidor, que zerava as questões às 21h daqui.
    # disciplina = matéria de hoje da fonte única do front (cronograma
    # vigente/concurso/explorar); sem ela, vale a grade por dia da semana.
    _garantir_colunas_modelos()
    return cockpit_svc.hoje(db, aluno, tz_offset_minutos=tz_offset_minutos,
                            disciplina_do_dia=disciplina,
                            preset=cockpit_svc.preset_efetivo(db, aluno, preset))


@app.get("/cockpit/topicos")
def cockpit_topicos(preset: str = Query("", max_length=20),
                    aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    _garantir_colunas_modelos()
    return cockpit_svc.listar_topicos(db, aluno, preset=preset)


@app.get("/cockpit/topico")
def cockpit_topico(disciplina: str = Query(..., max_length=120),
                   topico: str = Query(..., max_length=160),
                   preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    detalhe = cockpit_svc.detalhe_topico(db, aluno, disciplina, topico, preset=preset)
    if detalhe is None:
        raise HTTPException(404, "Tópico não encontrado no acervo.")
    return detalhe


class _NotaTopicoIn(_BaseModel):
    disciplina: str
    topico: str
    texto: str = ""


@app.put("/cockpit/nota")
def cockpit_nota(data: _NotaTopicoIn, aluno: str = Depends(aluno_id),
                 db: Session = Depends(get_db)):
    return cockpit_svc.salvar_nota(db, aluno, data.disciplina[:120],
                                   data.topico[:160], data.texto)


class _ItemGrifoIn(_BaseModel):
    ref: str
    titulo: str = ""
    disciplina: str = ""
    topico: str = ""


@app.post("/revisao/itens")
def criar_item_revisao(data: _ItemGrifoIn, aluno: str = Depends(aluno_id),
                       db: Session = Depends(get_db)):
    if not (data.ref or "").strip():
        raise HTTPException(400, "Grifo sem referência.")
    return cockpit_svc.criar_item_grifo(db, aluno, data.ref, data.titulo,
                                         data.disciplina, data.topico)


@app.post("/revisao/itens/{item_id}/concluir")
def concluir_item_revisao(item_id: int, aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    item = cockpit_svc.concluir_item(db, aluno, item_id)
    if item is None:
        raise HTTPException(404, "Item de revisão não encontrado.")
    return item


@app.get("/busca")
def busca_global(q: str = Query("", max_length=120),
                 preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    return cockpit_svc.busca(db, aluno, q, preset=preset)


@app.get("/busca/indice")
def busca_indice(preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    return cockpit_svc.indice_busca(db, aluno, preset=preset)


# ------------------------------------------- sessões de estudo (cronômetro)
# O cronômetro avisa iniciar/encerrar e o servidor grava a sessão com a
# duração calculada aqui (não aceita duração pronta do aparelho).
# Idempotente por client_id. Ver services/sessoes_estudo.py p/ o contrato.
@app.post("/sessoes-estudo/iniciar")
def iniciar_sessao_estudo(data: SessaoEstudoIniciarIn,
                          aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    sessao, retomada = sessoes_svc.iniciar(
        db, aluno, client_id=data.client_id or "", tipo=data.tipo,
        disciplina=data.disciplina, topico=data.topico,
        meta_segundos=data.meta_segundos, iniciado_em=data.iniciado_em or "")
    return {**sessoes_svc.sessao_out(sessao), "retomada": retomada}

@app.post("/sessoes-estudo/{sessao_id}/encerrar")
def encerrar_sessao_estudo(sessao_id: int, data: SessaoEstudoEncerrarIn,
                           aluno: str = Depends(aluno_id),
                           db: Session = Depends(get_db)):
    sessao = sessoes_svc.encerrar(
        db, aluno, sessao_id, pausas_segundos=data.pausas_segundos,
        encerrado_em=data.encerrado_em or "", abandonada=data.abandonada)
    if sessao is None:
        raise HTTPException(404, "Sessão de estudo não encontrada.")
    return sessoes_svc.sessao_out(sessao)

@app.get("/sessoes-estudo/atual")
def sessao_estudo_atual(aluno: str = Depends(aluno_id),
                        db: Session = Depends(get_db)):
    sessao = sessoes_svc.atual(db, aluno)
    return {"sessao": sessoes_svc.sessao_out(sessao) if sessao else None}

@app.get("/sessoes-estudo/resumo")
def sessao_estudo_resumo(tz_offset_minutos: int = Query(-180, ge=-720, le=840),
                         aluno: str = Depends(aluno_id),
                         db: Session = Depends(get_db)):
    return sessoes_svc.resumo(db, aluno, tz_offset_minutos=tz_offset_minutos)

@app.get("/sessoes-estudo/historico")
def sessao_estudo_historico(limite: int = Query(30, ge=1, le=200),
                            aluno: str = Depends(aluno_id),
                            db: Session = Depends(get_db)):
    return {"sessoes": sessoes_svc.historico(db, aluno, limite)}


# ------------------------------------------------------------ simulado (Fase 4)
# Prova estilo edital: 20 Gerais peso 1 + 40 Específicos peso 2 = 100,
# 3 horas, sem feedback durante e sem gabarito na tela antes de entregar.
# Respostas salvas no servidor: sair e voltar retoma onde parou, com o
# relógio correndo. Entregar gera uma tentativa por questão (branco =
# erro) e alimenta estatísticas/revisão espaçada sem duplicar.
def _simulado_do_dono(db: Session, simulado_id: int, aluno: str) -> Simulado:
    simulado = db.query(Simulado).filter_by(id=simulado_id, owner_id=aluno).first()
    if not simulado:
        raise HTTPException(404, "Simulado não encontrado.")
    return simulado_svc.reparar_prazo(db, simulado)


@app.post("/simulados")
def criar_simulado(data: SimuladoIn | None = None, aluno: str = Depends(aluno_id),
                   db: Session = Depends(get_db)):
    """Inicia o simulado (ou retoma o que já está em andamento)."""
    try:
        simulado, retomado = simulado_svc.criar(
            db, aluno, _owners(db, aluno),
            duracao_segundos=(data.duracao_segundos if data and data.duracao_segundos
                              else simulado_svc.DURACAO_PADRAO))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    out = simulado_svc.detalhe(db, simulado)
    out["retomado"] = retomado
    return out


@app.get("/simulados/atual")
def simulado_atual(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Simulado em andamento para retomar; se o tempo zerou, ele já vem
    entregue automaticamente (tempo_esgotado=true, com resultado)."""
    simulado = simulado_svc.atual(db, aluno)
    if not simulado:
        return {"simulado": None}
    return {"simulado": simulado_svc.detalhe(db, simulado)}


@app.get("/simulados/historico")
def simulados_historico(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    return {"simulados": simulado_svc.historico(db, aluno)}


@app.get("/simulados/{simulado_id}")
def obter_simulado(simulado_id: int, aluno: str = Depends(aluno_id),
                   db: Session = Depends(get_db)):
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    prazo = simulado_svc.prazo_efetivo(simulado)
    if simulado.status == "em_andamento" and prazo \
            and datetime.utcnow() >= prazo:
        simulado = simulado_svc.entregar(db, simulado, tempo_esgotado=True)
    return simulado_svc.detalhe(db, simulado)


@app.put("/simulados/{simulado_id}/questoes/{ordem}")
def responder_simulado(simulado_id: int, ordem: int, data: SimuladoRespostaIn,
                       aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Salva (ou troca/desmarca) a resposta e a marcação de revisar.
    Sem feedback de acerto: a resposta só é conferida na entrega."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    if simulado.status != "em_andamento":
        raise HTTPException(409, "Este simulado já foi encerrado.")
    prazo = simulado_svc.prazo_efetivo(simulado)
    if prazo and datetime.utcnow() >= prazo:
        simulado_svc.entregar(db, simulado, tempo_esgotado=True)
        raise HTTPException(409, "O tempo do simulado acabou e ele foi entregue automaticamente.")
    item = (db.query(SimuladoQuestao)
            .filter_by(simulado_id=simulado.id, ordem=ordem).first())
    if not item:
        raise HTTPException(404, "Questão não encontrada neste simulado.")
    if data.resposta is not None:
        letra = data.resposta.strip().upper()
        if letra and letra not in tuple("ABCDE"):
            raise HTTPException(400, "Resposta inválida: use A, B, C, D, E ou vazio para desmarcar.")
        item.resposta = letra or None
    if data.marcada_revisar is not None:
        item.marcada_revisar = bool(data.marcada_revisar)
    db.commit()
    return {"ordem": item.ordem, "resposta": item.resposta,
            "marcada_revisar": bool(item.marcada_revisar)}


@app.post("/simulados/{simulado_id}/entregar")
def entregar_simulado(simulado_id: int, aluno: str = Depends(aluno_id),
                      db: Session = Depends(get_db)):
    """Entrega e corrige. Repetir a entrega devolve o mesmo resultado,
    sem duplicar tentativas. Prazo já zerado = tempo esgotado."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    if simulado.status == "abandonado":
        raise HTTPException(409, "Este simulado foi abandonado e não pode ser entregue.")
    prazo = simulado_svc.prazo_efetivo(simulado)
    esgotado = bool(simulado.status == "em_andamento" and prazo
                    and datetime.utcnow() >= prazo)
    simulado = simulado_svc.entregar(db, simulado, tempo_esgotado=esgotado)
    return simulado_svc.detalhe(db, simulado)


@app.post("/simulados/{simulado_id}/abandonar")
def abandonar_simulado(simulado_id: int, aluno: str = Depends(aluno_id),
                       db: Session = Depends(get_db)):
    """Abandona sem registrar tentativa (a tela confirma antes)."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    if simulado.status == "em_andamento":
        simulado.status = "abandonado"
        db.commit()
    return {"ok": True, "status": simulado.status,
            "message": "Simulado abandonado. Nenhuma resposta foi registrada no seu progresso."}


@app.get("/stats", response_model=StatsOut)
def stats(preset: str = Query("", max_length=20),
          aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    total_q = db.query(func.count(Question.id)).filter(Question.owner_id.in_(_owners(db, aluno)), Question.needs_review.isnot(True), Question.arquivada.isnot(True)).scalar() or 0
    # só conta tentativas corrigíveis (is_correct não nulo), pela
    # disciplina efetiva (prefixo explícito do enunciado manda sobre o
    # subject gravado), igual à lista de Questões e a Disciplinas —
    # agrupar pelo subject fazia Estatísticas divergir das outras telas
    rows = (db.query(Question.subject, Question.topic, Question.statement,
                     Attempt.is_correct)
            .join(Attempt, Attempt.question_id == Question.id)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.needs_review.isnot(True), Question.arquivada.isnot(True))
            .all())
    # apelidos antigos da mesma disciplina somam juntos ("Português" +
    # "Língua Portuguesa"), como nas outras telas
    agrupado: dict[str, list[int]] = {}
    for subject, topic, statement, is_correct in rows:
        efetiva, _ = curadoria.corrigir_disciplina(subject, topic, statement)
        chave = curadoria.disciplina_canonica(efetiva)
        atual = agrupado.setdefault(chave, [0, 0])
        atual[0] += 1; atual[1] += 1 if is_correct else 0
    preset = cockpit_svc.preset_efetivo(db, aluno, preset)
    # listagem por disciplina esconde fora-do-edital no DPE-PB; os
    # totais gerais abaixo NÃO zeram sem decisão do dono (reportado)
    by = [SubjectStat(subject=k, total=v[0], correct=v[1], wrong=v[0] - v[1])
          for k, v in sorted(agrupado.items())
          if not (preset == "dpe-pb" and curadoria.fora_do_edital_dpe(k))]
    avg = (db.query(func.avg(Attempt.elapsed_seconds)).join(Question, Question.id == Attempt.question_id)
           .filter(Attempt.owner_id == aluno, Question.needs_review.isnot(True)).scalar() or 0)
    attempts = sum(v[0] for v in agrupado.values()); correct = sum(v[1] for v in agrupado.values())
    return StatsOut(total_questions=total_q, attempts=attempts, correct=correct, wrong=attempts - correct, avg_seconds=int(avg), by_subject=by)

def level_for(rate: int) -> str:
    # Vermelho: estudar mais · Amarelo: estudar um pouco menos · Verde: só revisar
    return "red" if rate >= 50 else "yellow" if rate >= 25 else "green"

@app.get("/errors", response_model=ErrorsOut)
def errors(preset: str = Query("", max_length=20),
           aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    preset = cockpit_svc.preset_efetivo(db, aluno, preset)
    rows = (db.query(Attempt.question_id, Attempt.is_correct, Attempt.id, Question.subject, Question.topic, Question.statement, Question.source_question_number, Question.exam_board, Question.year, Question.orgao, Question.nivel, Question.fonte)
            .join(Question, Question.id == Attempt.question_id)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.needs_review.isnot(True))
            .order_by(Attempt.id.asc()).all())
    topics: dict[tuple, list[int]] = {}
    qs: dict[int, dict] = {}
    for qid, ok, _aid, subject, topic, statement, num, exam_board, year, orgao, nivel, fonte in rows:
        # disciplina efetiva (prefixo explícito manda), igual às outras
        # telas: erro de questão contaminada não cai no caderno errado
        subject, topic = curadoria.corrigir_disciplina(subject, topic, statement)
        if preset == "dpe-pb" and curadoria.fora_do_edital_dpe(subject):
            continue
        subject = curadoria.disciplina_canonica(subject)
        topic = curadoria.topico_canonico(subject, topic)
        t = topics.setdefault((subject, topic), [0, 0]); t[0] += 1; t[1] += 0 if ok else 1
        d = qs.setdefault(qid, dict(id=qid, subject=subject, topic=topic, statement=statement, source_question_number=num, wrong_count=0, attempts=0, last_correct=False, exam_board=exam_board or "", year=year, orgao=orgao or "", nivel=nivel or "", fonte=fonte or ""))
        d["attempts"] += 1; d["wrong_count"] += 0 if ok else 1; d["last_correct"] = bool(ok)
    topic_out = [TopicError(subject=k[0], topic=k[1], attempts=v[0], errors=v[1], error_rate=round(v[1] / v[0] * 100), level=level_for(round(v[1] / v[0] * 100))) for k, v in topics.items()]
    topic_out.sort(key=lambda t: (-t.error_rate, -t.errors))
    books: dict[str, list[ErrorQuestion]] = {}
    for d in qs.values():
        if d["wrong_count"] > 0:
            books.setdefault(d["subject"], []).append(ErrorQuestion(**{k: v for k, v in d.items() if k != "subject"}))
    notebooks = []
    for subject, items in books.items():
        items.sort(key=lambda e: (e.last_correct, -e.wrong_count, e.id))  # ainda erradas primeiro
        notebooks.append(Notebook(subject=subject, total_questions=len(items), open_questions=sum(1 for e in items if not e.last_correct), questions=items))
    notebooks.sort(key=lambda n: -n.open_questions)
    return ErrorsOut(topics=topic_out, notebooks=notebooks)

def filtros_prova(disciplina: str = Query(""), assunto: str = Query(""),
                  banca: str = Query(""), ano: str = Query(""),
                  orgao: str = Query(""), cargo: str = Query(""),
                  nivel: str = Query(""), fonte: str = Query(""),
                  subject: str = Query(""), topic: str = Query(""),
                  exam_board: str = Query(""), year: str = Query("")) -> dict:
    """Filtros de prova (Fase 1). Aceita nomes em português e os aliases em
    inglês do modelo. nivel=medio|superior; fonte=oficial_fcc|inedita|
    material_john. Sem filtro nenhum, o comportamento é o de antes."""
    brutos = {"disciplina": disciplina or subject, "assunto": assunto or topic,
              "banca": banca or exam_board, "ano": ano or year,
              "orgao": orgao, "cargo": cargo, "nivel": nivel, "fonte": fonte}
    try:
        return metadados.normalizar_filtros(brutos)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/questions", response_model=list[QuestionOut])
def list_questions(filtros: dict = Depends(filtros_prova), preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    q = db.query(Question).filter(Question.owner_id.in_(_owners(db, aluno)), Question.needs_review.isnot(True), Question.arquivada.isnot(True))
    # disciplina filtra pela efetiva (prefixo explícito), não pelo subject
    # gravado: tira do SQL e aplica depois da correção abaixo
    _filtros_sql = {k: v for k, v in (filtros or {}).items() if k != "disciplina"}
    linhas = metadados.aplicar_filtros(q, _filtros_sql).order_by(Question.id.asc()).all()
    # Prefixo explícito do enunciado manda na disciplina (correção na
    # leitura, sem reescrever o banco): filtro por disciplina fica puro.
    for x in linhas:
        x.statement = curadoria.descontaminar_enunciado(x.statement, x.topic)
        for _opt in ("option_a", "option_b", "option_c", "option_d", "option_e"):
            setattr(x, _opt, curadoria.limpar_alternativa(getattr(x, _opt)))
        x.subject, x.topic = curadoria.corrigir_disciplina(x.subject, x.topic, x.statement)
    disc = (filtros or {}).get("disciplina") or ""
    if disc:
        alvo = curadoria.disciplina_canonica(disc)
        linhas = [x for x in linhas if curadoria.disciplina_canonica(x.subject) == alvo]
    if cockpit_svc.preset_efetivo(db, aluno, preset) == "dpe-pb":
        linhas = [x for x in linhas if not curadoria.fora_do_edital_dpe(x.subject)]
    return linhas


_CACHE_FACETAS: dict = {}


@app.get("/questions/facetas")
def questions_facetas(filtros: dict = Depends(filtros_prova), preset: str = Query("", max_length=20),
                      aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Valores distintos + contagem por filtro (disciplina, assunto, banca,
    ano, órgão, cargo, nível médio×superior, fonte oficial×inédita), total e
    ids do filtro atual — para a tela mostrar a contagem antes de começar.
    A contagem de cada dimensão reflete os OUTROS filtros ativos."""
    # Cache curto em memória: são 9 contagens agrupadas por chamada e a
    # tela pede a cada filtro; 60s segura a rajada sem esconder mudança
    # por muito tempo (importação limpa o cache, ver importar_prova_catalogo).
    import time as _time
    donos = tuple(sorted(_owners(db, aluno)))
    preset = cockpit_svc.preset_efetivo(db, aluno, preset)
    chave = (donos, preset, tuple(sorted((filtros or {}).items())))
    agora = _time.time()
    guardado = _CACHE_FACETAS.get(chave)
    if guardado and agora - guardado[0] < 60:
        return guardado[1]
    resultado = metadados.facetas(db, list(donos), filtros, preset=preset)
    if len(_CACHE_FACETAS) > 64:
        _CACHE_FACETAS.clear()
    _CACHE_FACETAS[chave] = (agora, resultado)
    return resultado


@app.get("/questions/sessao", response_model=list[QuestionOut])
def questions_sessao(filtros: dict = Depends(filtros_prova),
                     tamanho: int = Query(20, ge=0, le=5000),
                     embaralhar: bool = Query(True),
                     modo: str = Query("all"),
                     preset: str = Query("", max_length=20),
                     aluno: str = Query("", max_length=64),
                     authorization: str = Header(""),
                     db: Session = Depends(get_db)):
    """Monta uma sessão já filtrada (provas anteriores): só traz questões do
    filtro. tamanho=0 = todas. modo=all|erros|nao (só-erros/só-não-respondidas
    exigem o aluno logado ou ?aluno=, como o resto do progresso)."""
    if modo not in ("all", "erros", "nao"):
        raise HTTPException(400, "Modo inválido: use all, erros ou nao.")
    # IDs primeiro (leves), questões completas só as que entram na sessão:
    # antes o acervo filtrado inteiro (milhares de enunciados+comentários)
    # era carregado na RAM para depois fatiar 20.
    dono_sessao = aluno_id(aluno, authorization, db)
    q = db.query(Question.id, Question.statement, Question.subject).filter(Question.owner_id.in_(_owners(db, dono_sessao)), Question.needs_review.isnot(True), Question.arquivada.isnot(True))
    # Dedupe por enunciado normalizado ANTES de fatiar: a mesma questão na
    # cópia pessoal e na base não entra duas vezes na sessão.
    _vistos: set = set(); ids = []
    _preset_sessao = cockpit_svc.preset_efetivo(db, dono_sessao, preset)
    _disc_sessao = (filtros or {}).get("disciplina") or ""
    _filtros_sql = {k: v for k, v in (filtros or {}).items() if k != "disciplina"}
    for _i, _st, _subj in metadados.aplicar_filtros(q, _filtros_sql).order_by(Question.id.asc()).all():
        _subj, _ = curadoria.corrigir_disciplina(_subj, "", _st)
        if _disc_sessao and curadoria.disciplina_canonica(_subj) != curadoria.disciplina_canonica(_disc_sessao):
            continue
        if _preset_sessao == "dpe-pb" and curadoria.fora_do_edital_dpe(_subj):
            continue
        _chave = banco_svc.chave_enunciado(_st)
        if _chave and _chave in _vistos:
            continue
        _vistos.add(_chave); ids.append(_i)
    if modo != "all":
        dono = dono_sessao
        rows = (db.query(Attempt.question_id, Attempt.is_correct)
                .filter(Attempt.owner_id == dono, Attempt.is_correct.isnot(None))
                .order_by(Attempt.id.asc()).all())
        ultimo: dict[int, bool] = {}
        for qid, ok in rows:
            ultimo[qid] = bool(ok)
        if modo == "erros":
            ids = [i for i in ids if ultimo.get(i) is False]
        else:
            ids = [i for i in ids if i not in ultimo]
    if embaralhar:
        import random as _random
        _random.shuffle(ids)
    if tamanho:
        ids = ids[:tamanho]
    if not ids:
        return []
    por_id = {x.id: x for x in db.query(Question).filter(Question.id.in_(ids)).all()}
    for x in por_id.values():
        x.statement = curadoria.descontaminar_enunciado(x.statement, x.topic)
        for _opt in ("option_a", "option_b", "option_c", "option_d", "option_e"):
            setattr(x, _opt, curadoria.limpar_alternativa(getattr(x, _opt)))
        x.subject, x.topic = curadoria.corrigir_disciplina(x.subject, x.topic, x.statement)
    return [por_id[i] for i in ids if i in por_id]


# ------------------------------------------------------------ curadoria do acervo
@app.post("/acervo/saneamento")
def acervo_saneamento(aplicar: bool = False, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """aplicar=false: só simula e devolve o relatório. aplicar=true: grava.
    Limpa cabeçalho/rodapé, converte disciplinas para o edital, separa questões
    com problema e remove duplicatas (o histórico de respostas vai para a cópia que fica)."""
    return saneamento.sanear(db, OWNER if _eh_admin(db, aluno) else aluno, aplicar)


@app.get("/acervo/classificacao")
def acervo_classificacao(aluno: str = Depends(aluno_id),
                         db: Session = Depends(get_db)):
    """Último relatório de classificação — só o dono do acervo (admin).

    GET nunca dispara classificação nem escrita (P0 v17.17j): sem
    relatório guardado, responde que não há, sem expor IDs/amostra."""
    if not _eh_admin(db, aluno):
        raise HTTPException(403, "Só o dono do acervo pode ver o relatório de classificação.")
    from .services import classificacao as _classificacao
    rel = _classificacao.relatorio_guardado(db)
    if rel is None:
        return {"disponivel": False,
                "mensagem": "Nenhuma rodada de classificação registrada ainda."}
    rel = dict(rel)
    rel.pop("amostra", None)
    rel.pop("incertas_ids", None)
    rel["disponivel"] = True
    return rel


@app.post("/acervo/classificacao")
def acervo_classificar(aplicar: bool = False, aluno: str = Depends(aluno_id),
                       db: Session = Depends(get_db)):
    """aplicar=false simula; aplicar=true grava. Só admin, só base
    compartilhada (nunca contas de alunos). Regra ampla = sugestão
    sem gravar; incerta continua a classificar."""
    if not _eh_admin(db, aluno):
        raise HTTPException(403, "Só o dono do acervo pode classificar.")
    from .services import classificacao as _classificacao
    rel = _classificacao.executar(db, aplicar=aplicar, owners=[OWNER])
    rel.pop("amostra", None)
    return rel


@app.get("/acervo/problemas")
def acervo_problemas(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    owners = _owners(db, aluno)
    qs = db.query(Question).filter(Question.owner_id.in_(owners), Question.needs_review.is_(True), Question.arquivada.isnot(True)).order_by(Question.id).all()
    nomes = dict(db.query(SourceFile.id, SourceFile.original_name).filter(SourceFile.owner_id.in_(owners)).all())
    return [dict(id=q.id, source_file_id=q.source_file_id, arquivo=nomes.get(q.source_file_id, ""),
                 numero=q.source_question_number, disciplina=q.subject,
                 motivos=q.review_reasons, enunciado=q.statement, alternativas=curadoria.opcoes_de(q),
                 gabarito=q.correct_option, sem_gabarito=not q.correct_option,
                 comentario=q.explanation) for q in qs]


@app.post("/acervo/problemas/{question_id}/gabarito")
def marcar_gabarito(question_id: int, data: GabaritoIn, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Curadoria com 1 clique: o John marca a alternativa correta de uma questão
    que veio sem gabarito. Se era só isso que faltava, ela entra no acervo na hora."""
    letra = (data.letra or "").strip().upper()
    if letra not in tuple("ABCDE"):
        raise HTTPException(400, "Letra inválida: use A, B, C, D ou E.")
    q = db.query(Question).filter(Question.id == question_id, Question.owner_id.in_([aluno] + ([OWNER] if _eh_admin(db, aluno) else []))).first()
    if not q:
        raise HTTPException(404, "Questão não encontrada.")
    if not (curadoria.opcoes_de(q).get(letra) or "").strip():
        raise HTTPException(400, f"A alternativa {letra} está vazia nesta questão.")
    q.correct_option = letra
    q.answer_verified = True
    saneamento.revalidar([q])
    db.commit()
    return {"ok": True, "id": q.id, "gabarito": letra, "needs_review": bool(q.needs_review),
            "motivos": q.review_reasons,
            "message": (f"Gabarito {letra} gravado. A questão entrou no acervo e já pode ser resolvida."
                        if not q.needs_review else
                        f"Gabarito {letra} gravado, mas a questão continua na Curadoria: {q.review_reasons}")}


@app.get("/disciplinas")
def disciplinas(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Disciplinas do edital na ordem oficial, inclusive as que ainda não têm questões."""
    # disciplina efetiva (prefixo explícito), igual a Questões/Disciplinas:
    # contar pelo subject gravado divergia das outras telas
    cont: dict[str, int] = {}
    for _subj, _st in db.query(Question.subject, Question.statement).filter(
            Question.owner_id.in_(_owners(db, aluno)), Question.needs_review.isnot(True), Question.arquivada.isnot(True)).all():
        _efetiva, _ = curadoria.corrigir_disciplina(_subj, "", _st)
        _chave = curadoria.disciplina_canonica(_efetiva)
        cont[_chave] = cont.get(_chave, 0) + 1
    return [dict(disciplina=d, questoes=cont.get(d, 0), grupo_vulneravel=d in curadoria.GRUPOS_VULNERAVEIS,
                 bloco="Conhecimentos Gerais" if i < 3 else "Conhecimentos Específicos" if i < 13 else "")
            for i, d in enumerate(curadoria.TODAS)]

@app.post("/attempts")
def save_attempt(data: AttemptIn, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # Idempotente quando vem client_id (resposta que nasceu offline ou
    # reenvio após falha de rede): nunca duplica tentativa/revisão.
    resultado = offline_svc.registrar_resposta(db, aluno, data.model_dump())
    if resultado["status"] == "recusada":
        db.rollback()
        raise HTTPException(404 if "acervo" in resultado.get("motivo", "") else 400,
                            resultado.get("motivo") or "Resposta recusada.")
    db.commit()
    return {"id": resultado.get("attempt_id"), "is_correct": resultado.get("is_correct"),
            "answer_verified": resultado.get("answer_verified", False),
            "correct_option": resultado.get("correct_option"),
            "revisao": resultado.get("revisao"),
            "duplicada": resultado["status"] == "duplicada"}


# ------------------------------------------------------------ modo offline
@app.get("/offline/pacote")
def offline_pacote(disciplina: str = Query("", max_length=120),
                   nivel: str = Query("medio", max_length=20),
                   preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id),
                   db: Session = Depends(get_db)):
    """Pacote de questões para baixar no aparelho e resolver sem
    internet: enunciado, alternativas, gabarito, comentário e selo de
    origem. Padrão nível médio; teto de tamanho protege o celular."""
    nivel_norm = (nivel or "").strip().lower()
    if nivel_norm not in ("", "medio", "superior"):
        raise HTTPException(400, "Nível inválido: use medio, superior ou vazio.")
    try:
        return offline_svc.montar_pacote(db, _owners(db, aluno), disciplina.strip(), nivel_norm,
                                        preset=cockpit_svc.preset_efetivo(db, aluno, preset))
    except ValueError as exc:
        raise HTTPException(413, str(exc))


@app.post("/attempts/sincronizar")
def sincronizar_respostas(data: SincronizarIn, aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    """Fila de respostas offline do aparelho, em lote e idempotente:
    sincronizar duas vezes não duplica progresso nem revisão espaçada.
    Recusadas voltam com o motivo e ficam guardadas no aparelho."""
    try:
        return offline_svc.sincronizar(
            db, aluno, [r.model_dump() for r in data.respostas])
    except ValueError as exc:
        db.rollback()
        raise HTTPException(413, str(exc))


# ---------------- banco pessoal de questões ----------------
@app.get("/banco/status")
def banco_status(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Banco do usuário: novo começa zerado; acervo base é opcional."""
    return banco_svc.status(db, aluno)


@app.post("/banco/ativar-base")
def banco_ativar_base(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Adiciona o acervo base gratuito ao banco pessoal (um toque)."""
    return banco_svc.ativar_base(db, aluno)


# ---------------- Lei seca ----------------
STALE_DAYS = 7

# As duas entradas da CF (Legislação e Constitucional) são o MESMO texto:
# compartilham a mesma linha guardada, nunca divergem.
_CHAVE_CANONICA = {"cf88-b": "cf88"}

def _sanitizar_texto_lei(texto: str) -> str:
    """Remove caracteres de controle (ex.: \x07/\x08 nos titulos da CF)
    apenas na resposta/exibicao; o banco nao e alterado."""
    limpo = "".join(c for c in (texto or "") if c in "\n\t" or ord(c) >= 32 and ord(c) != 127)
    return lei_seca.juntar_palavras_quebradas(limpo)

def _legal_row(db: Session, key: str):
    return db.query(LegalText).filter_by(
        owner_id=OWNER, key=_CHAVE_CANONICA.get(key, key)).first()

def _refresh_legal(db: Session, entry: dict, url: str | None = None) -> LegalText:
    row = _legal_row(db, entry["key"])
    target = url or (row.url if row and row.url else entry["url"])
    if not target:
        raise HTTPException(400, "Esta norma não tem endereço oficial cadastrado. Informe o link ou cole o texto.")
    try:
        text = lei_seca.fetch_law_text(target, entry.get("marker", ""), entry["key"])
    except Exception as exc:
        if row:
            row.last_error = str(exc)[:500]; db.commit()
        raise HTTPException(502, "Não consegui baixar o texto oficial agora. Tente de novo em instantes.")
    # Nunca troca uma copia boa por download cortado: se a nova vier
    # muito menor que a guardada (e a guardada nao estava truncada),
    # mantem a antiga e avisa. Grifos sao tabela separada, intocados.
    if row and row.content and len(text) < len(row.content) * 0.8:
        marker = entry.get("marker", "")
        antiga_truncada = bool(marker and not lei_seca.marker_present(marker, row.content))
        if not antiga_truncada:
            row.last_error = "download novo menor que a copia guardada; mantida a copia anterior"
            db.commit()
            raise HTTPException(502, "A fonte oficial devolveu um texto menor que o guardado, entao mantive a copia completa atual. Tente de novo em instantes.")
    if not row:
        row = LegalText(owner_id=OWNER,
                        key=_CHAVE_CANONICA.get(entry["key"], entry["key"]))
        db.add(row)
    row.url, row.content, row.fetched_at, row.last_error = target, text, datetime.utcnow(), ""
    db.commit(); db.refresh(row)
    return row

@app.get("/lei-seca")
def legal_catalog(db: Session = Depends(get_db)):
    rows = {r.key: r for r in db.query(LegalText).filter_by(owner_id=OWNER).all()}
    out = []
    for g in lei_seca.CATALOG:
        out.append({"group": g["group"], "subject": g["subject"], "topics": [
            {**t, "url": (rows[t["key"]].url if t["key"] in rows and rows[t["key"]].url else t["url"]),
             "downloaded": t["key"] in rows and bool(rows[t["key"]].content),
             "fetched_at": rows[t["key"]].fetched_at.isoformat() if t["key"] in rows else None}
            for t in g["topics"]]})
    return out

@app.get("/lei-seca/{key}")
def legal_text(key: str, db: Session = Depends(get_db)):
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    row = _legal_row(db, key)
    warning = ""
    # cópia guardada cortada (ex.: CF sem o art. 250) é tratada como vencida e baixa de novo
    truncated = bool(row and row.content and entry.get("url") and (
        (entry.get("marker") and not lei_seca.marker_present(entry["marker"], row.content))
        or "�" in row.content[:5000] or "Art." not in row.content
        or lei_seca.texto_fragmentado(row.content)
        or lei_seca.texto_com_historico(row.content)
        or lei_seca.texto_com_residuo(row.content)))
    stale = row is None or not row.content or truncated or (row.url and row.fetched_at < datetime.utcnow() - timedelta(days=STALE_DAYS))
    if stale and (entry["url"] or (row and row.url)):
        try:
            row = _refresh_legal(db, entry)
        except HTTPException as exc:
            if not row or not row.content:
                raise
            warning = "Mostrando a cópia guardada neste servidor; a fonte oficial não respondeu agora."
    if not row or not row.content:
        raise HTTPException(404, "Ainda não há texto desta norma. Informe o link oficial ou cole o texto.")
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": _sanitizar_texto_lei(row.content), "warning": warning}

@app.post("/lei-seca/{key}/refresh")
def legal_refresh(key: str, user: User = Depends(_exigir_login), db: Session = Depends(get_db)):
    # P0.2: baixar a lei de novo força download no servidor e muda o texto
    # compartilhado — só o dono do acervo (mesma regra do PUT /lei-seca).
    if not _eh_admin(db, f"user:{user.id}"):
        raise HTTPException(403, "Atualizar o texto oficial da lei é só para o dono do acervo.")
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    row = _refresh_legal(db, entry)
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": _sanitizar_texto_lei(row.content), "warning": ""}

def _lei_para_questoes(db: Session, key: str, data: GerarQuestoesIn):
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    row = _legal_row(db, key)
    truncated = bool(row and row.content and entry.get("url") and (
        (entry.get("marker") and not lei_seca.marker_present(entry["marker"], row.content))
        or "�" in row.content[:5000] or "Art." not in row.content
        or lei_seca.texto_fragmentado(row.content)
        or lei_seca.texto_com_historico(row.content)
        or lei_seca.texto_com_residuo(row.content)))
    if (row is None or not row.content or truncated) and (entry["url"] or (row and row.url)):
        row = _refresh_legal(db, entry)
    if not row or not row.content:
        raise HTTPException(404, "Ainda não há texto desta norma. Abra a lei primeiro.")
    if not data.articles.strip():
        raise HTTPException(400, "Selecione ao menos um artigo para gerar questões.")
    return entry, row


@app.post("/lei-seca/{key}/questoes")
async def legal_generate_questions(key: str, data: GerarQuestoesIn,
                                   user: User = Depends(_exigir_login),
                                   db: Session = Depends(get_db)):
    """Questões inéditas geradas só dos artigos selecionados (treino separado, fora do acervo)."""
    _limitar_uso(user, "gerar_questoes")  # P0.2: IA só logado, com teto
    entry, row = _lei_para_questoes(db, key, data)
    try:
        return await run_in_threadpool(
            questoes_geradas.generate, entry["title"], row.content,
            data.articles, data.quantidade, None, data.novo)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Não consegui gerar as questões agora: {exc}")


@app.post("/lei-seca/{key}/questoes/banco")
def legal_bank_questions(key: str, data: GerarQuestoesIn):
    """Banco do Spider: questões pré-geradas e etiquetadas por artigo.
    Instantâneo, sem IA. Só entrega questão do artigo/trecho selecionado;
    se faltar, avisa quantas faltam para completar por IA."""
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    if not data.articles.strip():
        raise HTTPException(400, "Selecione ao menos um artigo para buscar no banco.")
    try:
        return banco_spider.buscar(key, data.articles, data.quantidade, data.excluir_ids)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/lei-seca/{key}/questoes/stream")
def legal_generate_questions_stream(key: str, data: GerarQuestoesIn,
                                    user: User = Depends(_exigir_login),
                                    db: Session = Depends(get_db)):
    """Mesma geração, em streaming NDJSON: cada questão chega assim que
    fica pronta, sem esperar o lote inteiro (era 1-3min de espera)."""
    import json as _json
    _limitar_uso(user, "gerar_questoes")  # P0.2: IA só logado, com teto
    entry, row = _lei_para_questoes(db, key, data)
    titulo, conteudo = entry["title"], row.content

    def eventos():
        try:
            for evento in questoes_geradas.generate_stream(
                    titulo, conteudo, data.articles, data.quantidade, novo=data.novo):
                yield _json.dumps(evento, ensure_ascii=False) + "\n"
        except Exception as exc:
            yield _json.dumps({"tipo": "erro", "detail": str(exc)},
                              ensure_ascii=False) + "\n"

    return StreamingResponse(eventos(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store",
                                      "X-Accel-Buffering": "no"})


@app.put("/lei-seca/{key}")
def legal_set_source(key: str, data: LegalSource, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    if not _eh_admin(db, aluno):
        raise HTTPException(403, "O texto oficial da lei é compartilhado e só pode ser alterado pelo dono do acervo.")
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    # SSRF: url gravada junto com texto colado também passa pela allowlist
    # (ela vira o alvo do próximo refresh).
    if data.url and not lei_seca.host_ok(data.url):
        raise HTTPException(400, "Use um link https de site oficial (planalto.gov.br, al.pb.gov.br…).")
    if data.content and data.content.strip():
        row = _legal_row(db, key)
        if not row:
            row = LegalText(owner_id=OWNER, key=_CHAVE_CANONICA.get(key, key)); db.add(row)
        row.content, row.fetched_at, row.last_error = data.content.strip(), datetime.utcnow(), ""
        if data.url: row.url = data.url
        db.commit(); db.refresh(row)
    elif data.url:
        if not lei_seca.host_ok(data.url):
            raise HTTPException(400, "Use um link https de site oficial (planalto.gov.br, al.pb.gov.br…).")
        row = _refresh_legal(db, entry, data.url)
    else:
        raise HTTPException(400, "Envie url ou content.")
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": _sanitizar_texto_lei(row.content), "warning": ""}
