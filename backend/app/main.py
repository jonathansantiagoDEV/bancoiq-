from pathlib import Path
from typing import Annotated
import hashlib
import logging
import os
import shutil
import tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Query, Request, Header
from fastapi.exceptions import RequestValidationError
from fastapi import Path as _FPath  # Path ja e o do pathlib
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import case, func, cast, Integer, String, or_, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from datetime import datetime, timedelta, timezone
from .models import SourceFile, Question, Attempt, ImportStatus, LegalText, User, LocalClaim, MapaMental, RevisaoEspacada, Simulado, SimuladoQuestao, DestaqueTexto, NotaTopico, ItemRevisao, BancoUsuario, SessaoEstudo, CronogramaProgresso, CronometroEstado, EstadoConta
from .schemas import ImportOut, QuestionOut, AttemptIn, SincronizarIn, SourceOut, StatsOut, SubjectStat, TopicError, ErrorQuestion, Notebook, ErrorsOut, LegalSource, GerarQuestoesIn, GabaritoIn, RegistrarIn, EntrarIn, AuthOut, UsuarioOut, ReivindicarIn, PreferenciasIn, MapaOut, SimuladoIn, SimuladoRespostaIn, RecuperarSenhaIn, RedefinirSenhaIn, AceitarTermosIn, CronogramaIn, CronometroIn, EstadoIn, SessaoEstudoIniciarIn, SessaoEstudoEncerrarIn, LeiPropriaIn, detalhe_validacao_seguro

# S-137: id de caminho fora do bigint estoura na query do Postgres
# (500) em vez do 404 amigavel — mesma classe do S-134. Faixa
# generosa: id real e positivo e cabe folgado no bigint.
_IdPath = Annotated[int, _FPath(ge=1, le=9223372036854775807)]
# S-146: chave de caminho em texto (prova_id, key da Lei seca)
# sem teto era varrida inteira no catalogo e na query; a real e
# slug curto. Teto generoso: gigante recusa 422, 404 segue igual.
_ChavePath = Annotated[str, _FPath(max_length=128)]

def _sem_tz(valor):
    # S-449/S-450/S-451: Postgres timestamptz volta aware; o
    # relogio interno e naive UTC (classe S-387/S-428/S-431).
    if valor is not None and valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # S-628: aware no extremo do calendario estoura a
            # conversao p/ UTC; vale o limite (max/min), igual ao
            # S-568 nos servicos, nunca 500 no login/destaque/lei.
            return (datetime.max if valor.utcoffset() < timedelta(0)
                    else datetime.min)
    return valor

def _bool_legado(valor):
    # S-604: is_correct legado fora de 0/1 ("false"/"true" em
    # texto, 2) lido pelo ORM vira True sempre (bool("false")):
    # erro antigo contava acerto em /stats e sumia de /errors e
    # do resumo. Leitura pelo CAST p/ texto + este helper (padrao
    # S-595): afirmativo/negativo explicito vale, resto vale None
    # (sem acerto/erro provavel), nunca acerto inventado.
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return True if valor == 1 else False if valor == 0 else None
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto in ("true", "1", "sim"):
            return True
        if texto in ("false", "0", "nao", "não"):
            return False
    return None

def _flag_linha(db, modelo, coluna, linha_id) -> bool:
    # S-678: flag gravada em texto ("false") lia True no ORM;
    # pelo CAST, so afirmativo explicito liga (padrao S-595).
    bruto = (db.query(cast(coluna, String))
             .filter(modelo.id == linha_id).scalar())
    return _bool_legado(bruto) is True


def _texto_legado(valor) -> str:
    # S-630: campo nao-texto legado (BLOB/int) vale vazio na
    # leitura, igual ao QuestionOut (S-592); o pre-processamento
    # da lista/sessao estourava antes de chegar no schema.
    return valor if isinstance(valor, str) else ""

_AFIRMATIVOS_LEGADO = ("true", "1", "sim")

def _flag_afirmativa(coluna):
    # S-641..S-644: flag legada em texto ("true"/"sim" de coluna
    # antiga sem tipo forte) nao casa is_(True)/isnot(True) no
    # SQL ('true' IS NOT 1): curadoria/arquivada ressuscitava na
    # lista/sessao/stats/erros/disciplinas/imports/catalogo e
    # sumia da fila de curadoria; S-726 idem nos caminhos de
    # importacao (gabarito separado/duplicado/sem-gabarito).
    # Leitura pelo CAST p/ texto +
    # afirmativo explicito (padrao S-629/S-631); negativa/NULL/
    # lixo segue como o isnot(True) de hoje.
    return func.lower(func.trim(cast(coluna, String))).in_(
        _AFIRMATIVOS_LEGADO)

def _flag_nao_afirmativa(coluna):
    return func.coalesce(
        func.lower(func.trim(cast(coluna, String))), ""
    ).notin_(_AFIRMATIVOS_LEGADO)

def _data_ou_minima(valor):
    # S-472: comparar aware x naive (ou NULL x datetime) estoura
    # com TypeError; normaliza p/ UTC ingenuo e NULL vale a data
    # mais antiga possivel (sem vencimento = vence ja; sem data
    # de nota = a mais velha), nunca 500 na comparacao.
    return _sem_tz(valor) or datetime.min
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
from .services import lei_seca, ai_extract, questoes_geradas, banco_spider, answer_key, saneamento, curadoria, seed, auth as auth_svc, mapas as mapas_svc, metadados, catalogo, revisao as revisao_svc, cockpit as cockpit_svc, edital_verticalizado as edital_svc, simulado as simulado_svc, leitura_voz, comentarios_oficiais, offline as offline_svc, banco as banco_svc, comercial as comercial_svc, sessoes_estudo as sessoes_svc, curadoria


_schema_garantido = False
import threading as _threading_schema
_schema_trava = _threading_schema.Lock()
def _garantir_schema_uma_vez():
    """S-160 (L11): caminho quente (cronograma/cronometro/estado) nao
    chama create_all a cada leitura/escrita; a primeira chamada do
    processo cria tabelas/colunas e as seguintes nao fazem nada."""
    if _schema_garantido:
        return
    with _schema_trava:
        if not _schema_garantido:
            _garantir_colunas_modelos()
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
                # S-261: NULL = conta legada (caminho antigo); True =
                # senha conhecida; False = so Google.
                if "senha_definida" not in _cols_user:
                    _con.execute(_text("ALTER TABLE users ADD COLUMN senha_definida BOOLEAN"))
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

# S-153: 422 sem ecoar o input (NaN/Infinity no eco quebrava a
# serializacao do proprio erro e virava 500).
@app.exception_handler(RequestValidationError)
async def _validacao_segura(request, exc):
    return JSONResponse(
        {"detail": detalhe_validacao_seguro(exc.errors())},
        status_code=422)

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
# pública para não dormir.
# S-775 (incidente 2026-12-31): 750h/mês grátis NÃO cobrem um serviço
# acordado 24h com deploys de hora em hora (instância antiga+nova contam
# juntas) — estourar suspende o serviço até o mês seguinte. Ping só
# 06:00-23:59 America/Fortaleza (pausa do John 00:00-05:59 dorme de
# verdade e economiza ~180h/mês); primeiro acesso da manhã paga o
# cold start de ~1min, que a tela já sabe esperar.
def _keepalive_ativo(hora_utc: int) -> bool:
    hora_fortaleza = (hora_utc - 3) % 24
    return 6 <= hora_fortaleza <= 23

def _keepalive():
    import time as _time
    import urllib.request as _urlreq
    from datetime import datetime as _dt, timezone as _tz
    url = os.environ.get("KEEPALIVE_URL", "https://bancoiq.onrender.com/health")
    while True:
        _time.sleep(600)
        if not _keepalive_ativo(_dt.now(_tz.utc).hour):
            continue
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

# S-060: teto de corpo nao-multipart por rota, antes do parse.
# Upload multipart ja tinha teto em fluxo (_receber_upload 15/40 MB),
# mas JSON era parseado inteiro na RAM sem limite: POST /auth/entrar
# com centenas de MB (sem login) prendia a memoria do processo
# (Render gratuito, 512 MB). Padrao 2 MB cobre o uso real (foto de
# perfil 400 mil caracteres, nota 20 mil, lote offline); /estado e
# /destaques/sincronizar ficam com 40 MB pelo teto legitimo que ja
# existia (80 itens x 400 mil / sync em lote) e PUT /lei-seca/{key}
# com 16 MB p/ o texto oficial integral. Conferido pelo
# Content-Length e tambem no fluxo (chunked sem o cabecalho).
# Registrado antes do CORS = dentro dele: o 413 sai com CORS e com
# os cabecalhos de seguranca do S-058.
# S-076 (auditoria G1): o S-060 pulava o teto p/ QUALQUER multipart,
# entao bastava forjar Content-Type multipart numa rota JSON p/ o
# corpo gigante voltar a caber na RAM sem login. Agora multipart so
# tem teto proprio nas rotas de upload de verdade (/imports, /mapas,
# /edital/mapear), com teto TOTAL do corpo (arquivo + campos de
# texto, que o parser guarda na RAM) contado em fluxo sem
# bufferizar; multipart em qualquer outra rota cai no teto normal.
def _teto_corpo(caminho: str, metodo: str) -> int:
    if caminho in ("/estado", "/destaques/sincronizar"):
        return 40 * 1024 * 1024
    if metodo == "PUT" and caminho.startswith("/lei-seca/"):
        return 16 * 1024 * 1024
    return 2 * 1024 * 1024

def _teto_multipart(caminho: str, metodo: str) -> int | None:
    """Teto total do corpo nas rotas de upload (arquivo + campos).
    None = rota sem upload: multipart nela vale o teto normal."""
    if metodo != "POST":
        return None
    if caminho == "/imports":
        return (settings.max_upload_mb + 1) * 1024 * 1024
    if caminho in ("/mapas", "/edital/mapear"):
        return 16 * 1024 * 1024  # arquivo 15 MB + folga p/ campos/texto
    return None

def _resposta_413() -> JSONResponse:
    return JSONResponse(
        {"detail": "Pedido grande demais. Reduza o conteudo e tente de novo."},
        status_code=413)

@app.middleware("http")
async def limite_corpo(request, call_next):
    if request.method not in ("POST", "PUT", "PATCH"):
        return await call_next(request)
    tipo = (request.headers.get("content-type") or "").lower()
    teto_upload = (_teto_multipart(request.url.path, request.method)
                   if tipo.startswith("multipart/form-data") else None)
    teto = teto_upload if teto_upload is not None else _teto_corpo(
        request.url.path, request.method)
    declarado = request.headers.get("content-length") or ""
    # S-484: int() de milhares de digitos estoura o limite de
    # conversao (ValueError -> 500) e digito unicode ('²'.isdigit()
    # e True) idem. So ASCII conta, sem converter gigante: mais de
    # 18 digitos significativos ja passa de qualquer teto; o resto
    # cai na contagem do fluxo abaixo.
    digitos = (declarado.lstrip("0")
               if declarado.isascii() and declarado.isdigit() else "")
    if digitos and (len(digitos) > 18 or int(digitos) > teto):
        return _resposta_413()
    if teto_upload is not None:
        # Upload legitimo: conta em fluxo sem guardar o corpo na RAM
        # (o arquivo segue p/ o spool em disco do parser e p/ o teto
        # proprio do _receber_upload). Chunked sem Content-Length
        # tambem e barrado: ao passar do teto, o fluxo e cortado e a
        # resposta vira 413.
        estado = {"total": 0, "estourou": False, "cortado": False}
        receber_original = request._receive

        async def receber_contando():
            if estado["cortado"]:
                return {"type": "http.disconnect"}
            mensagem = await receber_original()
            if mensagem.get("type") == "http.request":
                estado["total"] += len(mensagem.get("body") or b"")
                if estado["total"] > teto:
                    estado["estourou"] = True
                    estado["cortado"] = True
                    return {"type": "http.request", "body": b"",
                            "more_body": False}
            return mensagem

        request._receive = receber_contando
        resposta = await call_next(request)
        if estado["estourou"]:
            # Drena a resposta do handler p/ nao deixar tarefa presa
            # no middleware, e devolve o 413.
            async for _pedaco in resposta.body_iterator:
                pass
            return _resposta_413()
        return resposta
    corpo = bytearray()
    async for pedaco in request.stream():
        corpo.extend(pedaco)
        if len(corpo) > teto:
            return _resposta_413()
    request._body = bytes(corpo)
    return await call_next(request)


# S-737 (ordem John 2026-12-30 20:52): visitante fechado + acesso pago.
# Toda rota de dados exige sessao valida E entitlement (compra Kiwify
# aprovada no e-mail da conta, ou conta principal/admin). Publico so:
# health, auth (entrar/criar/Google/recuperar/termos/eu/preferencias/
# LGPD da propria conta), status comercial, webhook Kiwify (assinatura
# propria) e agents (chave propria). MCP /mcp confere entitlement na
# chave (mcp_connector); /mcp/chaves passa por aqui como rota de dados.
# Registrado antes do CORS = dentro dele: 401/403 saem com CORS.
_ROTAS_PUBLICAS = ("/health", "/comercial/status", "/webhooks/kiwify")
def _rota_publica(caminho: str) -> bool:
    return (caminho in _ROTAS_PUBLICAS or caminho.startswith("/auth/")
            or caminho.startswith("/agents/") or caminho == "/mcp")

@app.middleware("http")
async def portao_comercial(request, call_next):
    caminho = request.url.path
    if request.method == "OPTIONS" or _rota_publica(caminho):
        return await call_next(request)
    auth = (request.headers.get("authorization") or "").strip()
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if not token:
        return JSONResponse(
            {"detail": "Entre com a conta da compra para acessar o Editalize.",
             "codigo": "sem_login"}, status_code=401)
    from .database import SessionLocal as _SL_gate
    db = _SL_gate()
    try:
        _garantir_schema_uma_vez()
        user = auth_svc.usuario_do_token(db, token)
        if not user:
            return JSONResponse(
                {"detail": "Sua sessão foi encerrada ou expirou (a conta aceita um aparelho por vez). Entre de novo para continuar.",
                 "codigo": "sessao_encerrada"}, status_code=401)
        if not comercial_svc.tem_acesso(db, user):
            return JSONResponse(
                {"detail": "Acesso não liberado para esta conta. Entre com o e-mail usado na compra ou adquira o acesso.",
                 "codigo": "sem_acesso"}, status_code=403)
    finally:
        db.close()
    return await call_next(request)

# CORS restrito (lote 1): produção sempre liberada; previews só os do
# projeto bancoiq (regex no config) — nunca qualquer *.vercel.app com
# credenciais. CORS_ORIGINS do ambiente soma origens extras (ex.: local).
_origens_cors = sorted({o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()}
                       | {"https://bancoiq.vercel.app", "http://localhost:3000"})
app.add_middleware(CORSMiddleware, allow_origins=_origens_cors, allow_origin_regex=settings.cors_origin_regex, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# S-058: cabecalhos de seguranca em TODA resposta da API (o front ja
# tem os dele, S-052; a API respondia sem nenhum). Registrado depois
# do CORS = middleware mais externo: vale tambem para preflight e
# para o 500 do show_errors. setdefault nao sobrescreve rota que ja
# define o seu (ex.: arquivo de mapa com nosniff/CSP sandbox do SVG).
# Sem CSP generica aqui: PDF/SVG inline do mapa nao pode quebrar.
@app.middleware("http")
async def cabecalhos_seguranca(request, call_next):
    resposta = await call_next(request)
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    resposta.headers.setdefault("Referrer-Policy", "no-referrer")
    resposta.headers.setdefault("X-Frame-Options", "DENY")
    return resposta

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

@app.get("/health")
async def health():
    # S-775: async = roda no event loop, sem disputar o threadpool com
    # pedidos presos no banco e sem tocar no banco. Health tem que
    # responder mesmo com o pool esgotado — é ele que diz se o processo
    # está vivo.
    return {"status": "ok", "service": "dpe-pb-questoes"}

@app.get("/comercial/status")
def comercial_status(authorization: str = Header("", max_length=512),
                     db: Session = Depends(get_db)):
    """S-737: tela de venda/entrada consulta checkout (env) e, se houver
    sessao, se o acesso esta liberado. Sem sessao, so o checkout."""
    _garantir_schema_uma_vez()
    token = _token_do_header(authorization)
    user = auth_svc.usuario_do_token(db, token) if token else None
    return comercial_svc.status_acesso(db, user)

@app.post("/webhooks/kiwify")
async def webhook_kiwify(request: Request, db: Session = Depends(get_db)):
    """S-737: receptor Kiwify (doc oficial: POST JSON, ?signature=
    HMAC-SHA1 do corpo cru com o token do webhook). Sem token no
    servidor, recusa (503) em vez de aceitar assinatura de chave vazia."""
    if not (getattr(settings, "kiwify_webhook_token", "") or "").strip():
        return JSONResponse({"detail": "Webhook não configurado."},
                            status_code=503)
    corpo = await request.body()
    if not comercial_svc.assinatura_valida(
            corpo, request.query_params.get("signature", "")):
        return JSONResponse({"detail": "Assinatura inválida."},
                            status_code=401)
    import json as _json_wh
    try:
        payload = _json_wh.loads(corpo.decode("utf-8"))
    except Exception:
        return JSONResponse({"detail": "Payload inválido."}, status_code=400)
    _garantir_schema_uma_vez()
    return comercial_svc.processar_webhook(db, payload)


# ------------------------------------------------- leitura em áudio
# Narrador neutro gerado no servidor (voz neural pt-BR), igual em
# qualquer aparelho. Opcional: só sintetiza quando o aluno pede.
from pydantic import BaseModel as _BaseModel, Field as _Field, field_validator as _field_validator

class _LerIn(_BaseModel):
    # S-135: o servico de voz roda regex no texto inteiro e so
    # depois corta em 6000 caracteres; teto generoso evita varrer
    # texto gigante a cada pedido.
    texto: str = _Field(max_length=20000)

# P0.2: recurso pago/limitado (áudio, IA, download de lei) só com login e
# com teto por usuário — sem isto, qualquer pessoa com a URL da API gasta
# a cota. Tetos generosos p/ o uso real e baixos p/ abuso. Memória do
# processo, mesmo padrão do limite de login; reiniciar zera a janela.
_LIMITES_USO = {"leitura": 120, "gerar_questoes": 30, "mapear_edital": 10, "importar_ia": 30, "registrar": 10, "importar_visitante": 20, "mapa": 30, "destaque_novo": 2000, "tentativa_nova": 2000, "sessao_nova": 120, "simulado_novo": 30, "item_revisao_novo": 500, "nota_nova": 200, "reivindicar_novo": 20, "reprocessar_visitante": 30, "acervo_pesado": 10, "banco_base_novo": 20, "entrar_google": 60, "offline_pacote": 30, "questoes_lista": 120, "quadro_erros": 120, "busca_global": 600, "busca_indice": 60, "tela_hoje": 300, "cockpit_topicos": 300, "cockpit_topico": 600, "estatisticas": 1200, "revisao_hoje": 600, "stats_assuntos": 300, "questoes_facetas": 1200, "questoes_sessao": 300, "disciplinas_lista": 600, "destaques_lista": 600, "mapas_lista": 300, "imports_lista": 600, "provas_catalogo": 600, "tentativas_resumo": 1200, "acervo_problemas": 300, "lei_seca_catalogo": 600, "lei_seca_texto": 600, "sessao_estudo_atual": 1200, "sessao_estudo_resumo": 600, "sessao_estudo_historico": 600, "simulado_atual": 3600, "simulados_historico": 600, "simulado_detalhe": 600, "imports_preview": 600, "mapa_arquivo": 300, "banco_status": 600, "cronograma_leitura": 600, "cronometro_leitura": 600, "estado_leitura": 600, "simulado_resposta": 3600, "simulado_entregar": 300, "simulado_abandonar": 300, "item_revisao_concluir": 1200, "sessao_estudo_encerrar": 600, "import_apagar": 300, "import_sem_gabarito": 300, "mapa_apagar": 300, "progresso_apagar": 60, "preferencias": 600, "termos_aceitar": 60, "sair": 600, "redefinir_senha": 120, "cronograma_escrita": 600, "cronometro_escrita": 1200, "estado_escrita": 1200, "gabarito_curadoria": 600, "lei_refresh": 60, "lei_fonte": 60, "questoes_banco": 600, "classificacao_leitura": 300, "auth_eu": 1200, "termos_leitura": 600, "imports_status": 600, "entrar": 300, "recuperar_senha": 60, "reivindicar_repete": 60}  # por hora, por usuário (registrar/importar_visitante, mapa, destaque, tentativa, sessao, simulado, item de revisao, nota, reprocessar, acervo pesado e ativar base de visitante entrar_google, pacote offline e lista de questoes e quadro de erros de visitante: por IP real, S-019/S-022/S-023/S-024/S-026/S-027/S-028/S-031/S-032/S-039/S-040/S-041/S-042/S-043/S-044/S-045/S-046/S-047/S-048/S-050/S-051 escritas e rotas restantes (sair/redefinir sempre pelo IP real; logado pela conta, visitante pelo IP real; 404 nao queima); S-049 (lei seca sempre pelo IP real, rota publica sem aluno; simulado_atual 3600 pelo polling de 5 s da tela de prova); reivindicar_novo pela conta, S-030)
_uso_recente: dict[str, list[float]] = {}
# S-035: teto de CHAVES do contador acima. A chave leva o IP real do
# visitante (registrar, importar_visitante e os demais tetos de
# visitante): IP que nunca volta deixava a entrada guardada para
# sempre, pois a janela de 1h só é conferida ao reler a mesma chave
# — enxurrada de IPs = memória crescendo sem limite (mesma classe do
# S-034 nos contadores de login/reset).
_USO_MAX_CHAVES = 10000

def _limitar_chaves_uso() -> None:
    """Mantém _uso_recente com no máximo _USO_MAX_CHAVES chaves:
    primeiro purga as vencidas/vazias; se ainda passar, sai a mais
    antiga que NÃO está no teto do recurso (balde cheio está
    limitando alguém e é preservado; só sai se não houver outra).
    Evacua em lote até 90% do teto para não varrer o dict a cada
    inserção sob enxurrada."""
    if len(_uso_recente) <= _USO_MAX_CHAVES:
        return
    import time as _time
    agora = _time.time()
    for chave in list(_uso_recente):
        recentes = [t for t in _uso_recente[chave] if agora - t < 3600]
        if recentes:
            _uso_recente[chave] = recentes
        else:
            del _uso_recente[chave]
    if len(_uso_recente) <= _USO_MAX_CHAVES:
        return
    alvo = int(_USO_MAX_CHAVES * 0.9)
    ordenadas = sorted(
        _uso_recente,
        key=lambda c: (len(_uso_recente[c]) >= _LIMITES_USO.get(
                           c.split("|", 1)[0], 0),
                       _uso_recente[c][-1] if _uso_recente[c] else 0.0))
    for chave in ordenadas[:len(_uso_recente) - alvo]:
        del _uso_recente[chave]

# S-141: Authorization com teto generoso (512) nos 6 pontos do main.py;
# token real tem dezenas de caracteres, gigante recusa 422 antes do hash.
def _exigir_login(authorization: str = Header("", max_length=512), db: Session = Depends(get_db)) -> User:
    h = (authorization or "").strip()
    token = h[7:].strip() if h.lower().startswith("bearer ") else ""
    user = auth_svc.usuario_do_token(db, token) if token else None
    if not user:
        raise HTTPException(401, "Entre para usar este recurso.")
    return user

def _limitar_uso(user: User, recurso: str) -> None:
    _limitar_uso_dono(f"user:{user.id}", recurso)

def _limitar_uso_dono(dono: str, recurso: str) -> None:
    import time as _time
    agora = _time.time()
    chave = f"{recurso}|{dono}"
    recentes = [t for t in _uso_recente.get(chave, []) if agora - t < 3600]
    if len(recentes) >= _LIMITES_USO[recurso]:
        _uso_recente[chave] = recentes
        raise HTTPException(429, "Limite de uso deste recurso atingido por agora. "
                                 "Espere um pouco e tente de novo.")
    recentes.append(agora)
    _uso_recente[chave] = recentes
    _limitar_chaves_uso()

def _dono_cota(request, aluno: str) -> str:
    # S-049: logado cota pela conta; visitante pelo IP real (o id
    # do aparelho em ?aluno= e trocavel). Chamada interna sem
    # request cota pelo dono.
    return aluno if aluno.startswith("user:") or request is None \
        else f"ip:{_ip_real(request)}"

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
                    headers={"Cache-Control": "private, no-store"})  # S-155 (L14): audio de texto do usuario

OWNER = "local-dev"  # acervo base compartilhado (catálogo opcional)

def _owners(db: Session, dono: str) -> list[str]:
    return banco_svc.owners_visiveis(db, dono)

def _eh_admin(db: Session, dono: str) -> bool:
    """Dono do acervo base/conta principal (S-415): regra unica em
    cockpit.conta_principal (ADMIN_EMAILS, senao menor User.id).
    So ele gerencia a base compartilhada e tem cronograma pessoal."""
    return cockpit_svc.conta_principal(db, dono)

def aluno_id(aluno: str = Query("", max_length=64), authorization: str = Header("", max_length=512),
             db: Session = Depends(get_db)) -> str:
    """Dono do progresso: logado (Bearer válido) = a conta, em qualquer
    dispositivo; visitante = id aleatório do aparelho em ?aluno=.
    Token presente mas inválido/expirado = 401 (o site pede login de novo,
    em vez de cair silenciosamente no progresso do aparelho)."""
    token = _token_do_header(authorization)
    if (authorization or "").strip():
        # S-366: cabecalho presente sem "Bearer <token>" ("Bearer"
        # pelado, outro esquema, token cru) e token presente
        # invalido: 401, nunca cair no visitante do ?aluno=.
        user = auth_svc.usuario_do_token(db, token) if token else None
        if not user:
            raise HTTPException(401, "Sua sessão foi encerrada ou expirou (a conta aceita um aparelho por vez). Entre de novo para continuar.")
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
        # S-619: concurso legado com NaN/1e999 saia cru no
        # UsuarioOut (JSON invalido no login); nao-finito vale
        # null so nele, igual ao _json_legado.
        c = _json.loads(getattr(u, "concurso_json", "") or "",
                        parse_constant=lambda _c: None,
                        parse_float=_float_json_legado)
        return c if isinstance(c, dict) and c.get("nome") else None
    except Exception:
        return None

def _usuario_out(u: User, db: Session | None = None) -> UsuarioOut:
    # S-415: flag do servidor, front libera cronograma pessoal so nela
    # S-511: created_at texto legado nao tem tzinfo/isoformat de
    # datetime; sem data de verdade vale None, nunca 500 no login.
    _acesso = comercial_svc.status_acesso(db, u) if db is not None else {"acesso_liberado": False, "acesso_ate": None, "checkout_url": ""}
    return UsuarioOut(id=u.id, email=u.email, nome=u.name or "", tema=u.tema or "automatico", criado_em=_sem_tz(u.created_at).isoformat() + "Z" if isinstance(getattr(u, "created_at", None), datetime) else None, foto=getattr(u, "foto_perfil", "") or "", termos_versao=getattr(u, "termos_versao", "") or "", termos_aceitos=bool(getattr(u, "termos_aceitos_em", None)), concurso=_concurso_da_conta(u), cronograma_pessoal=bool(db is not None and cockpit_svc.conta_principal(db, u)), acesso_liberado=bool(_acesso["acesso_liberado"]), acesso_ate=_acesso["acesso_ate"], checkout_url=_acesso["checkout_url"])

def _token_do_header(authorization: str) -> str:
    h = (authorization or "").strip()
    return h[7:].strip() if h.lower().startswith("bearer ") else ""

def usuario_atual(authorization: str = Header("", max_length=512), db: Session = Depends(get_db)) -> User:
    user = auth_svc.usuario_do_token(db, _token_do_header(authorization))
    if not user:
        raise HTTPException(401, "Sua sessão foi encerrada ou expirou (a conta aceita um aparelho por vez). Entre de novo para continuar.")
    return user

@app.post("/auth/registrar", response_model=AuthOut)
def registrar(data: RegistrarIn, request: Request, db: Session = Depends(get_db)):
    email = auth_svc.normalizar_email(data.email)
    if not auth_svc.email_valido(email):
        raise HTTPException(400, "Informe um e-mail válido, por exemplo voce@exemplo.com.")
    if len(data.senha or "") < 8:
        raise HTTPException(400, "A senha precisa ter pelo menos 8 caracteres.")
    if len(data.senha or "") > auth_svc.SENHA_MAX:
        raise HTTPException(400, "A senha é longa demais. Use no máximo "
                                 f"{auth_svc.SENHA_MAX} caracteres.")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Este e-mail já tem conta. Toque em Entrar e use sua senha.")
    # S-019: sem teto aqui, cadastro em massa multiplicava o teto de
    # IA/leitura por usuário. Conta só cadastro que vai criar conta
    # (inválido/duplicado acima não queima a cota do mesmo NAT).
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "registrar")
    user = User(email=email, name=(data.nome or "").strip()[:80], password_hash=auth_svc.hash_senha(data.senha), senha_definida=True,  # S-261
                termos_versao=auth_svc.TERMOS_VERSAO if data.aceitou_termos else "",
                termos_aceitos_em=datetime.utcnow() if data.aceitou_termos else None)
    try:
        db.add(user); db.commit(); db.refresh(user)
    except IntegrityError:
        # S-157/L5: cadastro simultaneo com o mesmo e-mail passava na
        # consulta acima e estourava a unicidade no commit (500). A
        # corrida perdida e o mesmo duplicado comum: 409.
        db.rollback()
        raise HTTPException(409, "Este e-mail já tem conta. Toque em Entrar e use sua senha.")
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user, db), expira_em=expira.isoformat())

def _ip_real(request: Request) -> str:
    # Atrás do proxy do Render, o IP real é o ÚLTIMO do X-Forwarded-For
    # (acrescentado pelo proxy); o começo da cadeia pode ser forjado pelo
    # cliente. Sem o header (local), vale o IP direto da conexão. P1.6.
    # S-143: so a cauda importa (ultimo item, do proxy); cadeia
    # forjada gigante nao e dividida inteira nem vira chave gigante.
    xff = request.headers.get("x-forwarded-for", "")[-512:]
    partes = [p.strip() for p in xff.split(",") if p.strip()]
    if partes:
        return partes[-1][:60]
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
    # S-259: freio de falhas nao cobre sucesso em loop (sessao nova
    # a cada chamada). Teto generoso pelo IP real (NAT de escola);
    # cobrado so no sucesso, falha segue no freio proprio.
    _limitar_uso_dono(f"ip:{ip}", "entrar")
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user, db), expira_em=expira.isoformat())

def _supabase_base_e_chave():
    """S-162: SUPABASE_URL/ANON_KEY do painel vem como humano cola:
    sem https://, com aspas/espaco nas pontas ou sufixo /auth/v1.
    Cru no httpx, isso levantava excecao (ou voltava 200 nao-JSON)
    e token apenas invalido respondia 503 em vez de 401."""
    # Espaco/quebra em qualquer ponto (colar de PDF/chat quebra a
    # linha no meio) nao faz parte de URL nem de chave.
    base = "".join((settings.supabase_url or "").split()).strip("\"'")
    base = base.rstrip("/")
    # URL do painel (supabase.com/dashboard/project/<ref>) colada no
    # lugar da URL do projeto: reconstrói a base da API pelo ref.
    if "supabase.com/dashboard/project/" in base:
        _ref = base.split("supabase.com/dashboard/project/", 1)[1]
        _ref = _ref.split("/")[0].split("?")[0]
        if _ref:
            base = f"https://{_ref}.supabase.co"
    if base.endswith("/auth/v1"):
        base = base[: -len("/auth/v1")].rstrip("/")
    if base and "://" not in base:
        base = "https://" + base
    elif base:
        # Env real 2026-12-24: "ttps://..." (perdeu o h ao colar).
        # Scheme que nao e http/https nao serve para o httpx:
        # repara para https mantendo o host como esta.
        _scheme, _resto = base.split("://", 1)
        if _scheme.lower() not in ("http", "https"):
            base = "https://" + _resto
    chave = "".join((settings.supabase_anon_key or "").split()).strip("\"'")
    return base, chave

class _SupabaseGoogleIn(_BaseModel):
    # S-135: JWT real tem ~1-2 mil caracteres; sem teto, token
    # gigante ia inteiro no header da chamada externa ao Supabase.
    access_token: str = _Field(max_length=8192)
    # Só no vínculo (conta com senha e e-mail ainda não verificado): a senha
    # atual prova que a conta local é da mesma pessoa do Google. P0.1.
    senha_atual: str = _Field(default="", max_length=10240)  # S-152: 10x SENHA_MAX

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
    _supabase_base, _supabase_chave = _supabase_base_e_chave()
    if not _supabase_base or not _supabase_chave:
        raise HTTPException(501, "Login com Google ainda não ativado no servidor. Use e-mail e senha por enquanto.")
    # S-040: sem teto aqui, cada chamada (mesmo com token invalido)
    # forcava um GET externo ao Supabase e token valido repetido
    # criava sessao nova sem limite; conta nova por este caminho
    # tambem nao passava pelo teto de cadastro por IP (S-019).
    # Cobrado pelo IP real antes da chamada externa; o 501 de nao
    # configurado acima nao queima cota.
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "entrar_google")
    import httpx as _httpx
    try:
        r = _httpx.get(_supabase_base + "/auth/v1/user",
                       headers={"apikey": _supabase_chave,
                                "Authorization": f"Bearer {data.access_token}"}, timeout=15)
    except Exception as _exc:
        # So a classe da excecao no log (nunca token/chave): sem isso,
        # URL/chave malformada no env vira 503 mudo impossivel de
        # diagnosticar de fora. S-162.
        logging.warning("Validacao Google falhou na chamada externa: %s",
                        type(_exc).__name__)
        raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    if r.status_code in (401, 403):
        raise HTTPException(401, "Login com Google inválido ou expirado. Tente de novo.")
    if r.status_code != 200:
        # S-162: 5xx/404 do Supabase e queda ou config errada do
        # servidor, nao token invalido da pessoa.
        logging.warning("Validacao Google: Supabase respondeu %s",
                        r.status_code)
        raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    # S-157/L4: resposta fora do schema (json quebrado, info nao-dict)
    # e falha de validacao externa, igual a rede fora: 503 honesto,
    # nunca 500 generico. Campo fora do tipo conta como ausente.
    try:
        info = r.json()
    except Exception:
        raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    if not isinstance(info, dict):
        raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    email_bruto = info.get("email")
    email = auth_svc.normalizar_email(email_bruto if isinstance(email_bruto, str) else "")
    if not auth_svc.email_valido(email):
        raise HTTPException(401, "A conta Google não informou um e-mail válido.")
    # P0.1: só aceita login que veio mesmo do Google, com e-mail confirmado.
    app_meta = info.get("app_metadata")
    app_meta = app_meta if isinstance(app_meta, dict) else {}
    identities = info.get("identities")
    # S-219: provider fora do tipo conta como ausente (padrao
    # S-157); str(lista/dict) viraria repr que nunca casa "google".
    def _provider_texto(valor):
        return valor.lower() if isinstance(valor, str) else ""
    providers = {_provider_texto(app_meta.get("provider"))}
    providers |= {_provider_texto(i.get("provider"))
                  for i in (identities if isinstance(identities, list) else [])
                  if isinstance(i, dict)}
    if "google" not in providers:
        raise HTTPException(401, "Este login não veio do Google. Use o botão Continuar com o Google ou entre com e-mail e senha.")
    # S-220: confirmacao so com carimbo de texto — lista/dict/
    # bool/numero sao truthy e contavam como e-mail confirmado
    # sem nenhum carimbo (padrao S-157: fora do tipo = ausente).
    def _confirmado_texto(valor):
        return isinstance(valor, str) and bool(valor.strip())
    if not (_confirmado_texto(info.get("email_confirmed_at"))
            or _confirmado_texto(info.get("confirmed_at"))):
        raise HTTPException(401, "O e-mail desta conta Google ainda não foi confirmado. Confirme o e-mail e tente de novo, ou entre com e-mail e senha.")
    meta = info.get("user_metadata")
    meta = meta if isinstance(meta, dict) else {}
    # S-219: nome so texto — lista/dict/bool/numero virava repr
    # gravado na conta ("['Pessoa']", "True"); full_name fora do
    # tipo nao esconde o name legitimo atras dele.
    _nome_bruto = meta.get("full_name")
    if not isinstance(_nome_bruto, str) or not _nome_bruto.strip():
        _nome_bruto = meta.get("name")
    nome = _nome_bruto.strip()[:80] if isinstance(_nome_bruto, str) else ""
    user = db.query(User).filter_by(email=email).first()
    if user is None:
        user = User(email=email, name=nome, email_verificado=True,
                    senha_definida=False,  # S-261: senha aleatoria desconhecida
                    password_hash=auth_svc.hash_senha(auth_svc.secrets.token_urlsafe(32)))
        try:
            db.add(user); db.commit(); db.refresh(user)
        except IntegrityError:
            # S-157/L5: outra requisicao criou a conta do mesmo e-mail
            # entre a consulta e o commit. Entra na que venceu a
            # corrida; se ela for conta de senha nao verificada, o
            # vinculo P0.1 abaixo continua valendo.
            db.rollback()
            user = db.query(User).filter_by(email=email).first()
            if user is None:
                raise HTTPException(503, "Não consegui validar o login com Google agora. Tente de novo.")
    # S-714: email_verificado legado em texto ("false") lia True
    # no ORM e pulava o vinculo P0.1; pelo CAST, so afirmativo
    # explicito entra direto (padrao S-678).
    if not _flag_linha(db, User, User.email_verificado, user.id):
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
        user.senha_definida = True  # S-261: provou a senha atual
        if nome and not (user.name or "").strip():
            user.name = nome
        db.commit()
    elif nome and not (user.name or "").strip():
        user.name = nome; db.commit()
    token, expira = auth_svc.criar_sessao(db, user)
    return AuthOut(token=token, usuario=_usuario_out(user, db), expira_em=expira.isoformat())

@app.post("/auth/sair")
def sair(request: Request, authorization: str = Header("", max_length=512), db: Session = Depends(get_db)):
    # S-050: loop sem token repetia delete+commit sem teto; cota
    # pelo IP real (sair legitimo e raro, 600/h nao aperta NAT).
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "sair")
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
    # S-021: IP real (último XFF, P1.6), não o do proxy — com o do
    # proxy a chave virava só e-mail e um atacante queimava a cota
    # de reset da vítima, que ficava sem conseguir pedir o link.
    ip = _ip_real(request)
    # S-259: freio por email|IP nao cobre rodar e-mails (consulta
    # ao banco e, com SMTP, e-mail para vitimas em massa). Teto
    # pelo IP real; 429 nao revela se o e-mail tem conta.
    _limitar_uso_dono(f"ip:{ip}", "recuperar_senha")
    chave = f"{email}|{ip}"
    configurado = auth_svc.email_configurado()
    if not auth_svc.reset_bloqueado(chave):
        auth_svc.registrar_pedido_reset(chave)
        user = db.query(User).filter_by(email=email).first() \
            if auth_svc.email_valido(email) else None
        if user is not None and configurado:
            token = auth_svc.criar_token_reset(db, user)
            # S-117: segundo plano, sem revelar conta pelo tempo
            auth_svc.enviar_email_reset_async(user, token)
    return {"ok": True,
            "entrega": "email" if configurado else "indisponivel",
            "message": ("Se este e-mail tiver conta, enviamos um link para "
                        "redefinir a senha (vale por 1 hora)."
                        if configurado else
                        "A recuperação por e-mail ainda não está configurada "
                        "neste servidor. Fale com o responsável pelo Editalize "
                        "para recuperar o acesso.")}

@app.post("/auth/redefinir-senha")
def redefinir_senha(data: RedefinirSenhaIn, request: Request, db: Session = Depends(get_db)):
    """Consome o token do e-mail (uso único, 1h) e troca a senha,
    revogando as sessões abertas. Erro genérico para token inválido,
    expirado ou já usado."""
    # S-050: chute de token em loop consultava o banco sem teto
    # (o pedido do link ja tinha limite; o consumo, nao). Cota pelo
    # IP real antes da consulta; uso legitimo e 1 vez.
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "redefinir_senha")
    if len(data.nova_senha or "") < 8:
        raise HTTPException(400, "A senha precisa ter pelo menos 8 caracteres.")
    # S-318: senha longa demais caia no generico "Link invalido ou
    # expirado" sem consumir o token, mandando pedir link novo a toa.
    if len(data.nova_senha or "") > auth_svc.SENHA_MAX:
        raise HTTPException(400, "A senha é longa demais. Use no máximo "
                                 f"{auth_svc.SENHA_MAX} caracteres.")
    if not auth_svc.redefinir_senha(db, data.token or "", data.nova_senha):
        raise HTTPException(400, "Link inválido ou expirado. Peça um novo link de recuperação.")
    return {"ok": True, "message": "Senha redefinida. Entre com a nova senha."}

@app.get("/auth/termos")
def termos(request: Request):
    # S-051: texto integral sem teto; cota pelo IP real.
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "termos_leitura")
    return {"versao": auth_svc.TERMOS_VERSAO, "texto": auth_svc.TERMOS_TEXTO}

@app.post("/auth/termos/aceitar", response_model=UsuarioOut)
def aceitar_termos(data: AceitarTermosIn, user: User = Depends(usuario_atual),
                   db: Session = Depends(get_db)):
    _limitar_uso(user, "termos_aceitar")  # S-050
    user.termos_versao = auth_svc.TERMOS_VERSAO
    user.termos_aceitos_em = datetime.utcnow()
    db.commit()
    return _usuario_out(user, db)  # S-155 (L15): concurso na resposta

@app.get("/auth/eu", response_model=UsuarioOut)
def eu(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    _limitar_uso(user, "auth_eu")  # S-051: 1x por carga da pagina
    return _usuario_out(user, db)

def _data_prova_valida(valor) -> str:
    # S-155 (L7): data preenchida precisa ser data real AAAA-MM-DD;
    # vazia segue permitida (a definir). Legado ja gravado nao muda.
    # S-211: data nao-texto vale vazia; str() virava o repr da lista.
    texto = valor.strip() if isinstance(valor, str) else ""
    if not texto:
        return ""
    try:
        if len(texto) != 10:
            raise ValueError
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(400, "Data da prova inválida. Use uma data real no formato AAAA-MM-DD.")
    return texto


@app.put("/auth/preferencias", response_model=UsuarioOut)
def preferencias(data: PreferenciasIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    # S-050: foto ate 400 mil caracteres + edital em blocos, sem teto
    _limitar_uso(user, "preferencias")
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
            prefixos = {"data:image/jpeg;base64,": "image/jpeg",
                        "data:image/png;base64,": "image/png",
                        "data:image/webp;base64,": "image/webp"}
            prefixo = next((p for p in prefixos if foto.startswith(p)), None)
            if not prefixo:
                raise HTTPException(400, "Foto inválida: envie uma imagem JPEG, PNG ou WebP.")
            if len(foto) > 400_000:  # ~300 KB de imagem já redimensionada
                raise HTTPException(400, "Foto muito grande. Escolha uma imagem menor.")
            # S-267: prefixo nao prova imagem; decodifica estrito e
            # confere a assinatura contra o tipo declarado (lixo e
            # formato trocado eram gravados e devolvidos no perfil).
            import base64 as _b64
            try:
                dados_foto = _b64.b64decode(foto[len(prefixo):],
                                            validate=True)
            except Exception:
                raise HTTPException(400, "Foto inválida: envie uma imagem JPEG, PNG ou WebP.")
            if mapas_svc.detectar_tipo(dados_foto) != prefixos[prefixo]:
                raise HTTPException(400, "Foto inválida: envie uma imagem JPEG, PNG ou WebP.")
        user.foto_perfil = foto
    if data.concurso is not None:
        import json as _json
        c = data.concurso or {}
        # S-067: interior do dict e livre; conteiner nao-lista vira
        # vazio (400 amigavel/ignorado), nunca 500 nem letra a letra.
        def _lista(v):
            return v if isinstance(v, list) else []
        # S-211: campo nao-texto vale vazio; str() gravava o repr
        # "['...']" como nome/materia da conta.
        def _texto(v, teto):
            return v.strip()[:teto] if isinstance(v, str) else ""
        materias = list(dict.fromkeys(
            _texto(m, 160) for m in _lista(c.get("materias"))
            if _texto(m, 160)))[:30]
        # S-391: aceita "horasdia" minusculo e "2,5" com virgula,
        # gravando sempre o canonico horasDia (capa em 24 abaixo).
        horas = cockpit_svc._horas_dia_bruto(c) or 0
        preset = _texto(c.get("preset"), 20)
        if preset:
            # Preset/matéria padrão não entra em conta nova: só continua
            # em conta antiga que já o tinha salvo (principal do John).
            atual = _concurso_da_conta(user) or {}
            # S-415: auto-preset legado so grava na conta principal;
            # outra conta antiga nao recebe cronograma pessoal.
            # S-451: created_at aware (timestamptz) normaliza p/ UTC naive
            legado = (getattr(user, "created_at", None) is not None
                      and _sem_tz(user.created_at) < datetime(2026, 12, 21, 3, 0)
                      and cockpit_svc.conta_principal(db, user))
            if not (atual.get("preset") == preset or legado):
                raise HTTPException(400, "Cadastre as matérias do seu edital: conta nova não usa preset.")
        # Edital verticalizado da própria conta: blocos > matérias >
        # tópicos, só o que a pessoa revisou/confirmou. Matérias do
        # cronograma derivam daqui quando os blocos vêm preenchidos.
        blocos = []
        for bloco in _lista(c.get("blocos"))[:20]:
            if not isinstance(bloco, dict):
                continue
            materias_bloco = []
            for mat in _lista(bloco.get("materias"))[:40]:
                if isinstance(mat, dict):
                    nome_mat = _texto(mat.get("nome"), 160)
                    topicos = list(dict.fromkeys(
                        _texto(t, 160) for t in _lista(mat.get("topicos"))
                        if _texto(t, 160)))[:200]
                else:
                    nome_mat, topicos = _texto(mat, 160), []
                if nome_mat and nome_mat not in [m["nome"] for m in materias_bloco]:
                    materias_bloco.append({"nome": nome_mat, "topicos": topicos})
            if materias_bloco:
                blocos.append({"nome": _texto(bloco.get("nome"), 160) or "Edital",
                               "materias": materias_bloco})
        if blocos:
            materias = list(dict.fromkeys(
                m["nome"] for b in blocos for m in b["materias"]))[:40]
        limpo = {
            "nome": _texto(c.get("nome"), 80),
            "cargo": _texto(c.get("cargo"), 80),
            "banca": _texto(c.get("banca"), 40),
            "dataProva": _data_prova_valida(c.get("dataProva")),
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
    return _usuario_out(user, db)

@app.post("/edital/mapear")
async def edital_mapear(texto: str = Form("", max_length=1_000_000), file: UploadFile | None = File(None),  # S-140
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
    # S-122: sem truncar aqui — mapear corta em MAX_CHARS avisando
    # total x lido; truncar antes escondia o corte da pessoa.
    try:
        return await run_in_threadpool(edital_svc.mapear, conteudo)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

@app.get("/cronograma")
def cronograma_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    _limitar_uso(user, "cronograma_leitura")  # S-049
    import json as _json
    _garantir_schema_uma_vez()
    row = db.query(CronogramaProgresso).filter_by(owner_id=f"user:{user.id}").first()
    try:
        datas = _json.loads(row.datas) if row else []
    except Exception:
        datas = []
    # S-461: JSON de tipo errado (lista mista/texto/objeto legado)
    # estourava o sorted() ou saia fatiado; so data real sobrevive,
    # mesma regra da escrita, sem apagar as datas boas.
    if not isinstance(datas, list):
        datas = []
    return {"datas": sorted({d for d in datas if _data_real(d)}),
            "cronograma_pessoal": cockpit_svc.conta_principal(db, user)}

# S-029: teto TOTAL de datas do cronograma por conta. A uniao nunca
# apaga e a lista de entrada e ilimitada (a regex aceitava ate data
# inexistente): um PUT com milhoes de datas gravava uma linha gigante
# e o GET devolvia tudo a cada sincronia. O uso legitimo e dia de
# estudo concluido/pulado; 3660 = 10 anos de dias, folga larga.
_CRONOGRAMA_MAX_DATAS = 3660

def _data_real(valor) -> bool:
    import re as _re
    if not isinstance(valor, str) \
            or not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        return False
    try:
        datetime.strptime(valor, "%Y-%m-%d")
    except ValueError:
        return False
    return True

@app.put("/cronograma")
def cronograma_salvar(data: CronogramaIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    _limitar_uso(user, "cronograma_escrita")  # S-050
    """União, nunca apaga: concluir/pular em qualquer aparelho soma.
    Data nova além do teto total fica de fora sem erro (o aparelho
    guarda o local e reenvia); o já gravado nunca some, mesmo acima
    do teto."""
    import json as _json
    _garantir_schema_uma_vez()
    row = db.query(CronogramaProgresso).filter_by(owner_id=f"user:{user.id}").first()
    atuais = set()
    if row:
        try:
            _gravadas = _json.loads(row.datas)
            # S-461: so data real entra na uniao (lista mista legada
            # estourava o sorted final com TypeError)
            atuais = {d for d in _gravadas if _data_real(d)} \
                if isinstance(_gravadas, list) else set()
        except Exception: atuais = set()
    novas = sorted({d for d in (data.datas or []) if _data_real(d)} - atuais)
    vagas = max(0, _CRONOGRAMA_MAX_DATAS - len(atuais))
    todas = sorted(atuais | set(novas[:vagas]))
    if row:
        row.datas = _json.dumps(todas); row.atualizado_em = datetime.utcnow()
    else:
        db.add(CronogramaProgresso(owner_id=f"user:{user.id}", datas=_json.dumps(todas)))
    db.commit()
    return {"datas": todas,
            "cronograma_pessoal": cockpit_svc.conta_principal(db, user)}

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

def _float_json_legado(texto):
    # S-619: 1e999 gravado vira Infinity pelo parse_float (o
    # parse_constant so pega NaN/Infinity literais, classe
    # S-594/S-607); nao-finito vale null, so ele.
    valor = float(texto)
    return valor if valor == valor and abs(valor) != float("inf") else None

def _json_legado(bruto):
    """S-496/S-499: JSON gravado antes do S-153 pode trazer NaN/
    Infinity crus; o loads padrao aceita e a resposta saia com as
    constantes — JSON invalido que o navegador recusa inteiro.
    Constante suja vira null na leitura, sem apagar a linha.
    S-619: idem 1e999 aninhado, pelo parse_float."""
    import json as _json
    try:
        return _json.loads(bruto or "null",
                           parse_constant=lambda _c: None,
                           parse_float=_float_json_legado)
    except Exception:
        return None

@app.get("/cronometro")
def cronometro_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    _limitar_uso(user, "cronometro_leitura")  # S-049
    _garantir_schema_uma_vez()
    row = db.query(CronometroEstado).filter_by(owner_id=f"user:{user.id}").first()
    if not row:
        return {"estado": None, "atualizadoEm": 0}
    # S-497: atualizado_em_ms texto/legado derrubava no int() cru;
    # _quando_sync degrada o carimbo sujo p/ 0 (igual ao /estado).
    return {"estado": _json_legado(row.estado_json),
            "atualizadoEm": _quando_sync(row.atualizado_em_ms)}

@app.put("/cronometro")
def cronometro_salvar(data: CronometroIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    # S-050: front salva com debounce de 150 ms + retry; 1200/h folga
    _limitar_uso(user, "cronometro_escrita")
    """Mais recente vence: escrita velha (outro aparelho atrasado) não
    sobrescreve nem zera o estado novo; devolve o vencedor."""
    import json as _json
    _garantir_schema_uma_vez()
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
        vencedor = _json_legado(row.estado_json)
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
# S-025: teto TOTAL de chaves por conta. O lote (80) e o item (400 KB)
# ja tinham teto, mas o padrao de chave e aberto: repetir o PUT com
# chaves novas gravava linhas sem limite. As chaves legitimas do app
# sao ~35 prefixos (alguns com sufixo do dono); 200 e folga larga.
_ESTADO_MAX_CHAVES = 200
def _estado_chave_ok(chave: str) -> bool:
    import re as _re
    if chave in _ESTADO_NEGADAS: return False
    if any(chave.startswith(p) for p in ("bancoiq_lei_cache","bancoiq_hoje_cache","bancoiq_residuo","bancoiq_estado_meta","bancoiq_destaques","bancoiq_cronometro_estudos","bancoiq_cronometro_pos")):
        return False
    return bool(_re.fullmatch(r"bancoiq_[a-z0-9_]{1,80}", chave or ""))

def _estado_itens(user: User, db: Session) -> dict:
    _garantir_schema_uma_vez()
    itens = {}
    for row in db.query(EstadoConta).filter_by(owner_id=f"user:{user.id}").all():
        valor = _json_legado(row.valor_json)
        itens[row.chave] = {"valor": valor, "atualizadoEm": _quando_sync(row.atualizado_em_ms)}
    return {"itens": itens}

@app.get("/estado")
def estado_ler(user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    # S-049: devolve todas as chaves (ate 80 x 400 mil caracteres)
    _limitar_uso(user, "estado_leitura")
    return _estado_itens(user, db)

@app.put("/estado")
def estado_salvar(data: EstadoIn, user: User = Depends(usuario_atual), db: Session = Depends(get_db)):
    # S-050: grava ate 80 x 400 mil caracteres e devolve tudo; sync
    # do front a cada 20 s so sobe quando muda, 1200/h nao aperta
    _limitar_uso(user, "estado_escrita")
    """Mais recente vence por chave; escrita velha não sobrescreve."""
    import json as _json
    _garantir_schema_uma_vez()
    if len(data.itens or {}) > 80:
        raise HTTPException(400, "Itens demais numa sincronização.")
    rows = {r.chave: r for r in db.query(EstadoConta).filter_by(owner_id=f"user:{user.id}").all()}
    recusadas = []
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
        elif len(rows) >= _ESTADO_MAX_CHAVES:
            # S-025: chave nova alem do teto nao grava nem derruba o
            # lote (400 faria a sincronia legitima falhar em loop);
            # atualizar existente continua valendo sempre.
            recusadas.append(chave)
        else:
            row = EstadoConta(owner_id=f"user:{user.id}", chave=chave, valor_json=bruto, atualizado_em_ms=quando)
            db.add(row); rows[chave] = row
    db.commit()
    # S-102: devolver o estado sem cobrar cota de leitura — antes o
    # PUT commitava e podia responder 429 (escrita salva com cara de
    # falha, front repetia o sync) e cada escrita queimava 1 leitura.
    saida = _estado_itens(user, db)
    if recusadas:
        saida["recusadas"] = recusadas
    return saida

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
    if not claim:
        # S-030: teto de vinculos NOVOS por hora pela conta. Sem ele,
        # reivindicar ids falsos gravava uma linha LocalClaim por id e
        # rodava a varredura de migracao inteira, sem limite. Repetir
        # aparelho ja vinculado a propria conta nao queima cota.
        _limitar_uso(user, "reivindicar_novo")
    else:
        # S-259: repetir aparelho ja vinculado repetia a varredura
        # de migracao inteira sem cota. Teto pela conta.
        _limitar_uso(user, "reivindicar_repete")
    # S-077 (auditoria G2): o update em massa de Attempt estourava o
    # unique (owner_id, client_id) quando a mesma tentativa ja tinha
    # sincronizado logada e existia tambem no visitante — 500 inteiro
    # com rollback, e o progresso do aparelho nunca migrava. Mesmo
    # tratamento de destaques/sessoes: colisao = copia do visitante
    # sai (a da conta fica, sem duplicar), o resto migra.
    tentativas_conta = {c for (c,) in db.query(Attempt.client_id)
                        .filter(Attempt.owner_id == f"user:{user.id}",
                                Attempt.client_id.isnot(None)).all()}
    movidas = 0
    for tentativa in db.query(Attempt).filter(Attempt.owner_id == local).all():
        if tentativa.client_id and tentativa.client_id in tentativas_conta:
            db.delete(tentativa)
        else:
            tentativa.owner_id = f"user:{user.id}"
            if tentativa.client_id:
                tentativas_conta.add(tentativa.client_id)
            movidas += 1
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
            # S-678: concluida pelo CAST (texto "false" lia True e
            # a ativa do aparelho nao vencia a concluida da conta)
            if not _flag_linha(db, RevisaoEspacada,
                               RevisaoEspacada.concluida, linha.id) \
                    and (_flag_linha(db, RevisaoEspacada,
                                     RevisaoEspacada.concluida,
                                     existente.id)
                         or _data_ou_minima(linha.vencimento) < _data_ou_minima(existente.vencimento)):
                # S-472: copia normalizada; NULL nao grava na coluna
                # NOT NULL, vale vencer agora (sem data = vence ja)
                existente.etapa = linha.etapa
                existente.vencimento = _sem_tz(linha.vencimento) or datetime.utcnow()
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
            if _data_ou_minima(nota.atualizado_em or nota.criado_em) > _data_ou_minima(existente.atualizado_em or existente.criado_em):
                existente.texto = nota.texto
                # S-472: grava a data que venceu, normalizada (a
                # nota vencedora pode so ter criado_em aware)
                existente.atualizado_em = _sem_tz(nota.atualizado_em or nota.criado_em)
            db.delete(nota)
    itens_conta = {(i.tipo, i.ref): i for i in db.query(ItemRevisao)
                   .filter(ItemRevisao.owner_id == f"user:{user.id}").all()}
    for item in db.query(ItemRevisao).filter(ItemRevisao.owner_id == local).all():
        existente = itens_conta.get((item.tipo, item.ref))
        if existente is None:
            item.owner_id = f"user:{user.id}"
            itens_conta[(item.tipo, item.ref)] = item
        else:
            # S-678: idem concluido do card, pelo CAST
            if not _flag_linha(db, ItemRevisao,
                               ItemRevisao.concluido, item.id) \
                    and (_flag_linha(db, ItemRevisao,
                                     ItemRevisao.concluido,
                                     existente.id)
                         or _data_ou_minima(item.vencimento) < _data_ou_minima(existente.vencimento)):
                existente.etapa = item.etapa
                existente.vencimento = _sem_tz(item.vencimento) or datetime.utcnow()  # S-472
                existente.concluido = False
            db.delete(item)
    # Banco pessoal do aparelho (arquivos/questões importados como
    # visitante) e ativação do acervo base acompanham a conta.
    db.query(SourceFile).filter(SourceFile.owner_id == local).update(
        {SourceFile.owner_id: f"user:{user.id}"}, synchronize_session=False)
    db.query(Question).filter(Question.owner_id == local).update(
        {Question.owner_id: f"user:{user.id}"}, synchronize_session=False)
    banco_local = db.get(BancoUsuario, local)
    # S-678: base_ativada pelo servico (CAST, S-653); "false" em
    # texto ativava a base na conta que nunca ativou
    if banco_local is not None and banco_svc.base_ativada(db, local):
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
        qs = db.query(Question).filter_by(source_file_id=f.id).filter(_flag_nao_afirmativa(Question.arquivada)).all()
        applied += answer_key.apply_key(qs, key)
        saneamento.revalidar(qs)
        names.append(f.original_name)
    db.commit()
    if not key:
        msg = "Não consegui ler respostas neste arquivo de gabarito."
    elif base == "":
        # S-268: gabarito de nome pelado nao pareia com prova nenhuma;
        # guarda sem inventar pareamento e diz como aplicar.
        msg = (f"Gabarito com {len(key)} respostas guardado, mas o nome "
               f"“{record.original_name}” não diz de qual prova ele é, então "
               f"não apliquei em nenhuma questão. Renomeie para "
               f"“nome-da-prova_gabarito” (mesmo nome do arquivo de questões) "
               f"e envie de novo para aplicar sozinho.")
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
        if fid != record.id and base and answer_key.key_base(nome) == base:
            key = _key_from(db.get(SourceFile, fid), permitir_ia)
            qs = db.query(Question).filter_by(source_file_id=record.id).filter(_flag_nao_afirmativa(Question.arquivada)).all()
            n = answer_key.apply_key(qs, key)
            saneamento.revalidar(qs)
            db.commit()
            return n
    return 0


def _questao_do_scope(scope) -> int | None:
    """Id da questao num scope de destaque, ou None.

    S-422: o sync aceita scope livre; q:001:enunciado (zero a
    esquerda) e q:1 (sem sufixo) referenciam a mesma questao que
    q:1:enunciado. Comparar o texto cru nao reconhecia a
    referencia e apagar import/LGPD deixava o destaque orfao."""
    partes = (scope or "").split(":")
    if len(partes) >= 2 and partes[0] == "q" \
            and partes[1].isascii() and partes[1].isdigit():
        return int(partes[1])
    return None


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
        qid = _questao_do_scope(scope)  # S-422: zero a esquerda conta
        if qid is not None and qid in set(ids):
            com.add(qid)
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
            # S-704: concluida pelo CAST -- "false" em texto lia
            # True no ORM e a mescla nascia concluida com um lado
            # aberto (padrao S-678).
            outra.concluida = (
                _flag_linha(db, RevisaoEspacada,
                            RevisaoEspacada.concluida, outra.id)
                and _flag_linha(db, RevisaoEspacada,
                                RevisaoEspacada.concluida, rev.id))
            db.delete(rev)
    for sq in db.query(SimuladoQuestao).filter(
            SimuladoQuestao.question_id == origem_id).all():
        outra_sq = (db.query(SimuladoQuestao)
                    .filter_by(simulado_id=sq.simulado_id,
                               question_id=destino_id).first())
        if outra_sq is None:
            sq.question_id = destino_id
        else:
            # S-704: acertou/marcada pelo CAST -- "false"/"nao" em
            # texto liam True no ORM e a mescla inventava acerto/
            # marcacao (padrao S-678).
            _acertou = _bool_legado(
                db.query(cast(SimuladoQuestao.acertou, String))
                .filter(SimuladoQuestao.id == sq.id).scalar())
            _marcada = (
                _flag_linha(db, SimuladoQuestao,
                            SimuladoQuestao.marcada_revisar, outra_sq.id)
                or _flag_linha(db, SimuladoQuestao,
                               SimuladoQuestao.marcada_revisar, sq.id))
            if not outra_sq.resposta and sq.resposta:
                outra_sq.resposta, outra_sq.acertou = sq.resposta, _acertou
                outra_sq.attempt_id = sq.attempt_id
            outra_sq.marcada_revisar = _marcada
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
            # S-704: concluido pelo CAST, igual a revisao acima.
            outro.concluido = (
                _flag_linha(db, ItemRevisao, ItemRevisao.concluido,
                            outro.id)
                and _flag_linha(db, ItemRevisao, ItemRevisao.concluido,
                                item.id))
            db.delete(item)
    # S-422: scope com zero a esquerda/sem sufixo migra junto,
    # preservando o sufixo (enunciado/alt:<letra>) como estava.
    for destaque in db.query(DestaqueTexto).filter(
            DestaqueTexto.scope.like("q:%")).all():
        if _questao_do_scope(destaque.scope) == origem_id:
            sufixo = destaque.scope.split(":", 2)[2] \
                if destaque.scope.count(":") >= 2 else ""
            destaque.scope = f"q:{destino_id}" + (
                f":{sufixo}" if sufixo else "")
    db.flush()


def build_questions(db: Session, record: SourceFile, permitir_ia: bool = True) -> dict:
    """(Re)cria as questões de um arquivo: só questões + gabarito, já padronizadas."""
    if answer_key.key_base(record.original_name) is not None:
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
    for xid, xowner, stmt, oa, ob, oc, od, oe, xgab in (db.query(
            Question.id, Question.owner_id, Question.statement, Question.option_a, Question.option_b,
            Question.option_c, Question.option_d, Question.option_e, Question.correct_option)
            .filter(Question.owner_id.in_(banco_svc.owners_visiveis(db, record.owner_id)), ~Question.id.in_(old_ids or [0]),
                    _flag_nao_afirmativa(Question.arquivada))
            .yield_per(500)):
        # S-191: gabarito legado invalido ("F"/" "/alternativa vazia)
        # nao e gabarito: vale como ausente, senao duplicada com
        # gabarito valido vira "conflito" e nunca preenche a copia.
        _opts = {"A": oa, "B": ob, "C": oc, "D": od, "E": oe}
        _xg = (xgab or "").strip().upper()
        if _xg not in tuple("ABCDE") or not (_opts.get(_xg) or "").strip():
            _xg = ""
        # S-244: guardar o dono da copia; com copia propria e da base,
        # a propria manda (e nela que conflito/preenchimento caem).
        _k = curadoria.chave(stmt, _opts)
        if _k not in existentes or xowner == record.owner_id:
            existentes[_k] = (xid, _xg, xowner)
    novas: list[tuple[str, Question]] = []
    # chave -> id da questão que fica (nova, resolvida após o flush, ou
    # cópia já existente). É para ela que o histórico da antiga migra.
    destino_por_chave: dict[str, int | Question] = {}
    duplicadas = problemas = 0
    for q in parsed["questions"]:
        saneamento.curar(q, record.extracted_text or "", generico=saneamento._generico(db, record.owner_id))
        k = curadoria.chave(q["statement"], q["options"])
        if k in existentes or any(k == kk for kk, _ in novas):
            duplicadas += 1
            if k in existentes:
                xid, xgab, xowner = existentes[k]
                # S-244 GRAVE: duplicada contra a base compartilhada
                # nao escreve nela — usuario comum importando gabarito
                # diferente mandava a questao da base para a Curadoria
                # de todos, e sem gabarito gravava o dele como
                # verificado na base. So muta a copia o dono dela, ou
                # admin sobre a base (mesma guarda da Curadoria).
                pode_merger = (xowner == record.owner_id
                               or (xowner == OWNER
                                   and _eh_admin(db, record.owner_id)))
                ngab = (q.get("correct") or "").strip().upper()
                # S-191: gabarito importado invalido tambem nao vale
                # (nao conflita nem preenche como verificado).
                if ngab not in tuple("ABCDE") or \
                        not (q["options"].get(ngab) or "").strip():
                    ngab = ""
                if not (ngab and xgab and ngab != xgab):
                    # cópia que já estava no acervo é o par da antiga:
                    # o histórico migra para ela (colisão de unique é
                    # resolvida na migração, sem apagar nada). Com
                    # gabarito conflitante NÃO mescla (P1.5): a antiga
                    # com histórico fica arquivada e a cópia vai para a
                    # Curadoria, quem decide a letra é o dono.
                    destino_por_chave.setdefault(k, xid)
                if pode_merger and ngab and xgab and ngab != xgab:
                    alvo = db.get(Question, xid)
                    if alvo is not None:
                        motivo = f"gabarito conflitante: acervo {xgab} × importado {ngab}"
                        alvo.needs_review = True
                        if motivo not in (alvo.review_reasons or ""):
                            alvo.review_reasons = "; ".join([x for x in [(alvo.review_reasons or ""), motivo] if x])
                elif pode_merger and ngab and not xgab:
                    alvo = db.get(Question, xid)
                    if alvo is not None:
                        # S-191: xgab vazio aqui = ausente ou invalido
                        # na copia; o valido importado preenche.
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
        qs = db.query(Question).filter_by(source_file_id=record.id).filter(_flag_nao_afirmativa(Question.arquivada)).all()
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
async def import_file(request: Request, file: UploadFile = File(...),
                      banca: str = Form("", max_length=500), ano: str = Form("", max_length=32),
                      orgao: str = Form("", max_length=1000), cargo: str = Form("", max_length=1000),
                      nivel: str = Form("", max_length=100), fonte: str = Form("", max_length=100),  # S-140
                      prova_oficial: bool = Form(False),
                      aluno: str = Query("", max_length=64),
                      authorization: str = Header("", max_length=512),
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
    eh_gabarito = answer_key.key_base(file.filename or "") is not None
    if eh_gabarito:
        meta = metadados.montar_metadados()
    elif not metadados.tem_metadados(meta) and metadados.LOTE_RE.match(file.filename or ""):
        # Mesma regra do backfill: lote-NN é lote de inéditas nível médio.
        meta = metadados.montar_metadados(nivel="medio", fonte="inedita")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Formato não suportado. Envie PDF, Word (DOCX/DOC), ODT, RTF, TXT, HTML ou foto (JPG, PNG, HEIC…).")
    if dono.startswith("user:"):
        _limitar_uso_dono(dono, "importar_ia")  # S-018: IA da importação com teto, igual gerar_questoes
    else:
        # S-022: visitante importava 40 MB sem teto (disco + banco) e o
        # id do aparelho é trocável; a chave é o IP real. Formato
        # inválido acima não queima cota.
        _limitar_uso_dono(f"ip:{_ip_real(request)}", "importar_visitante")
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
        have = db.query(func.count(Question.id)).filter_by(source_file_id=existing.id).filter(_flag_nao_afirmativa(Question.arquivada)).scalar() or 0
        ja_entrou = have > 0 or (answer_key.key_base(existing.original_name) is not None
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
                for q in db.query(Question).filter_by(source_file_id=existing.id).filter(_flag_nao_afirmativa(Question.arquivada)).all():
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
    # S-103: original_name/mime_type sao String(255)/String(120) e o
    # Postgres recusa maior com 500 generico; truncar preservando a
    # extensao (mapas ja truncavam, importacao nao).
    _nome = filename or safe_name
    if len(_nome) > 255:
        _nome = _nome[:255 - len(suffix)] + suffix if suffix else _nome[:255]
    record = SourceFile(owner_id=dono, original_name=_nome, stored_path=str(target), mime_type=(content_type or "application/octet-stream")[:120], sha256=digest, extracted_text="", status=ImportStatus.uploaded)
    if metadados.tem_metadados(meta):
        metadados.aplicar_no_arquivo(record, meta)
    await run_in_threadpool(_extract, record, permitir_ia)
    db.add(record); db.commit(); db.refresh(record)
    parsed = await run_in_threadpool(build_questions, db, record, permitir_ia)
    return _import_out(record, parsed)

@app.get("/imports/status")
def imports_status(request: Request):
    # S-051: sem teto; cota pelo IP real (front 1x ao abrir Importar).
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "imports_status")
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


def _sem_gabarito_valido():
    # S-190: sem gabarito de verdade = ausente, fora de A-E ("F"/" ")
    # ou gabarito em alternativa vazia; minuscula normaliza e vale.
    # Mesma definicao da curadoria (S-189) na contagem do arquivo e
    # no apagar sem gabarito, senao os dois numeros divergem.
    letra = func.upper(func.trim(func.coalesce(Question.correct_option, "")))
    vazia = [and_(letra == L,
                  func.trim(func.coalesce(getattr(Question, f"option_{L.lower()}"), "")) == "")
             for L in "ABCDE"]
    return or_(letra.notin_(tuple("ABCDE")), *vazia)


@app.get("/imports", response_model=list[SourceOut])
def list_imports(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-047: 3 contagens agrupadas + lista de arquivos sem teto;
    # visitante troca de id, cota pelo IP real (logado, pela conta).
    # Front chama com cache de 30 s, uso real bem abaixo do teto.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "imports_lista")
    owners = _owners(db, aluno)
    counts = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).group_by(Question.source_file_id).all())
    probs = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), _flag_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).group_by(Question.source_file_id).all())
    no_ans = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id.in_(owners), _sem_gabarito_valido(), _flag_nao_afirmativa(Question.arquivada)).group_by(Question.source_file_id).all())
    # Só as colunas da listagem + tamanho do texto calculado no banco:
    # carregar extracted_text de todos os arquivos era pico de RAM à toa.
    # S-487: status como texto cru (cast) — linha legada com NULL
    # ou valor fora do enum derrubava a lista inteira com
    # AttributeError/LookupError; degrada so o campo sujo p/ vazio,
    # idem original_name/created_at NULL.
    # S-616: created_at/prova_oficial tambem pelo CAST p/ texto —
    # data em texto lixo estourava ja na query (processador
    # DateTime) e o bool() cru lia prova_oficial "false" como
    # oficial (padrao S-595/S-606); o SourceOut decide o resto.
    files = (db.query(SourceFile.id, SourceFile.original_name,
                      cast(SourceFile.status, String).label("status"),
                      func.coalesce(func.length(SourceFile.extracted_text), 0).label("chars"),
                      cast(SourceFile.created_at, String).label("created_at"),
                      SourceFile.banca, SourceFile.ano,
                      SourceFile.orgao, SourceFile.cargo, SourceFile.nivel,
                      SourceFile.fonte,
                      cast(SourceFile.prova_oficial, String).label("prova_oficial"))
             .filter(SourceFile.owner_id.in_(owners)).order_by(SourceFile.id.desc()).all())
    _status_ok = {s.value for s in ImportStatus}

    def _criado_iso(bruto):
        # S-616: data legivel sai em ISO como antes; texto lixo
        # vale vazio, sem derrubar a lista inteira.
        if isinstance(bruto, datetime):
            return bruto.isoformat()
        if isinstance(bruto, str) and bruto.strip():
            try:
                return datetime.fromisoformat(
                    bruto.strip().replace("Z", "+00:00")).isoformat()
            except ValueError:
                return ""
        return ""

    def _status_norm(bruto):
        # S-616: status gravado com caixa/espaco normaliza, igual
        # ao simulado (S-580); fora do enum segue vazio (S-487).
        status = bruto.strip().lower() if isinstance(bruto, str) else ""
        return status if status in _status_ok else ""

    return [SourceOut(id=f.id, original_name=f.original_name or "", status=_status_norm(f.status), extracted_characters=f.chars, questions=counts.get(f.id, 0), without_answer=no_ans.get(f.id, 0), with_problems=probs.get(f.id, 0), created_at=_criado_iso(f.created_at),
                      banca=f.banca or "", ano=f.ano, orgao=f.orgao or "", cargo=f.cargo or "",
                      nivel=f.nivel or "", fonte=f.fonte or "", prova_oficial=f.prova_oficial) for f in files]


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
    # S-108 (M-025): mesma regra das demais telas — needs_review
    # fora da contagem; e max(arquivo, orgao), porque importacao
    # parcial por arquivo nao pode esconder as ja etiquetadas.
    por_nome = (db.query(func.count(Question.id))
                .join(SourceFile, Question.source_file_id == SourceFile.id)
                .filter(Question.owner_id.in_(_owners(db, dono)), _flag_nao_afirmativa(Question.arquivada),
                        _flag_nao_afirmativa(Question.needs_review),
                        SourceFile.original_name == prova.get("arquivo_preparado", ""))
                .scalar() or 0)
    por_orgao = (db.query(func.count(Question.id))
                 .filter(Question.owner_id.in_(_owners(db, dono)), Question.fonte == "oficial_fcc", _flag_nao_afirmativa(Question.arquivada),
                         _flag_nao_afirmativa(Question.needs_review),
                         Question.orgao == prova.get("orgao", ""),
                         Question.cargo == prova.get("cargo", ""),
                         Question.year == prova.get("ano"))
                 .scalar() or 0)
    return max(por_nome, por_orgao)


@app.get("/provas/catalogo")
def provas_catalogo(request: Request, q: str = Query("", max_length=120),
                    nivel: str = Query("", max_length=20),
                    ano: str = Query("", max_length=4),
                    aluno: str = Depends(aluno_id),
                    db: Session = Depends(get_db)):
    # S-048: rele o JSON do catalogo do disco e faz 2 contagens
    # agrupadas sobre o acervo inteiro do dono, sem teto; visitante
    # troca de id, cota pelo IP real (logado, pela conta). Front
    # filtra com debounce de 300 ms, uso real bem abaixo do teto.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "provas_catalogo")
    if not banco_svc.acervo_visivel(db, aluno):
        # Ciclo 52: catalogo preparado (FCC/DPE) e do acervo base;
        # conta nova importa as proprias provas pelo Importar.
        return {"total": 0, "anos": [], "niveis": {"medio": 0, "superior": 0},
                "provas": []}
    try:
        nivel_norm = metadados.normalizar_nivel(nivel) if nivel else ""
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    provas = catalogo.filtrar(catalogo.carregar_catalogo(), q=q, nivel=nivel_norm, ano=ano)
    # 2 consultas agrupadas no lugar de até 46 (2 por prova): com o pool
    # apertado, o N+1 estourava os 30s do cliente (fiscalização 14:18).
    donos = _owners(db, aluno)
    # S-107 (M-025): needs_review fora, como facetas/lista/stats —
    # senao a mesma prova conta mais aqui que nas outras telas.
    por_arquivo = dict(
        db.query(SourceFile.original_name, func.count(Question.id))
        .join(Question, Question.source_file_id == SourceFile.id)
        .filter(Question.owner_id.in_(donos), _flag_nao_afirmativa(Question.arquivada),
                _flag_nao_afirmativa(Question.needs_review))
        .group_by(SourceFile.original_name).all())
    por_orgao = {
        (orgao or "", cargo or "", ano_q): n
        for orgao, cargo, ano_q, n in
        db.query(Question.orgao, Question.cargo, Question.year,
                 func.count(Question.id))
        .filter(Question.owner_id.in_(donos),
                Question.fonte == "oficial_fcc", _flag_nao_afirmativa(Question.arquivada),
                _flag_nao_afirmativa(Question.needs_review))
        .group_by(Question.orgao, Question.cargo, Question.year).all()}
    itens = []
    for p in provas:
        no_acervo = max(por_arquivo.get(p.get("arquivo_preparado", ""), 0),
                        por_orgao.get((p.get("orgao", ""), p.get("cargo", ""),
                                       p.get("ano")), 0))
        itens.append({**p, "ja_no_acervo": no_acervo > 0, "questoes_no_acervo": no_acervo})
    todas = catalogo.carregar_catalogo()
    return {
        "total": len(itens),
        # S-423: ano normalizado na carga (int ou None); sem ano
        # nao entra na lista de anos nem quebra a ordenacao.
        "anos": sorted({p["ano"] for p in todas
                        if isinstance(p.get("ano"), int)}, reverse=True),
        "niveis": {
            "medio": sum(1 for p in todas if p.get("nivel") == "medio"),
            "superior": sum(1 for p in todas if p.get("nivel") == "superior"),
        },
        "provas": itens,
    }


@app.post("/provas/catalogo/{prova_id}/importar", response_model=ImportOut)
async def importar_prova_catalogo(prova_id: _ChavePath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    if not banco_svc.acervo_visivel(db, aluno):
        raise HTTPException(403, "Conta nova comeca zerada: importe suas proprias provas pelo Importar.")
    prova = catalogo.buscar_prova(prova_id)
    if not prova:
        raise HTTPException(404, "Prova não encontrada no catálogo. Atualize a lista e tente de novo.")
    if aluno.startswith("user:"):
        _limitar_uso_dono(aluno, "importar_ia")  # S-018
    ja = _prova_no_acervo(db, prova, aluno)
    if ja:
        raise HTTPException(409, f"Esta prova já consta na base de questões "
                                 f"({ja} questões de {prova['orgao']} {prova['ano']} no acervo); nada foi duplicado.")
    if not aluno.startswith("user:"):
        # S-022: visitante repetia download oficial + importação sem
        # teto trocando o id do aparelho; chave pelo IP real (o 409
        # acima não queima cota).
        _limitar_uso_dono(f"ip:{_ip_real(request)}", "importar_visitante")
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
    # S-207: item de catalogo com ano/nivel invalidos recusava com
    # ValueError cru (500) depois do download oficial; vira erro
    # amigavel e nada e importado, como arquivo preparado ausente.
    try:
        meta = metadados.montar_metadados(
            banca=prova.get("banca", "FCC"), ano=prova.get("ano"), orgao=prova.get("orgao", ""),
            cargo=prova.get("cargo", ""), nivel=prova.get("nivel", ""),
            fonte="oficial_fcc", prova_oficial=True)
    except ValueError:
        raise HTTPException(500, "Esta prova do catálogo está com metadados "
                                 "inválidos (ano ou nível). Avise para o catálogo "
                                 "ser corrigido; nada foi importado.")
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
    """Apaga questões e as respostas registradas nelas (para o desempenho não ficar com 'fantasmas').

    Só para questão sem histórico de ninguém (reprocessar já
    conferiu): apagar arquivo importado passa por
    _apagar_questoes_arquivo, que preserva histórico alheio."""
    if not ids:
        return 0
    db.query(Attempt).filter(Attempt.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(RevisaoEspacada).filter(RevisaoEspacada.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(SimuladoQuestao).filter(SimuladoQuestao.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(Question).filter(Question.id.in_(ids)).delete(synchronize_session=False)
    return len(ids)


def _apagar_questoes_arquivo(db: Session, ids: list[int],
                             dono_arquivo: str) -> tuple[int, int]:
    """Apaga as questões de um arquivo sem destruir histórico alheio.

    S-245 GRAVE: apagar import da base compartilhada apagava
    tentativa/revisão/item de simulado de qualquer conta que usou
    a base (filtro só por question_id) e deixava card de
    erro/destaque órfãos. Questão com referência de outro dono
    (tentativa, revisão, simulado, card, destaque) é arquivada e
    desvinculada do arquivo — sai do acervo resolvível, histórico
    intacto, mesmo princípio do reprocessar e da LGPD. Sem
    referência alheia, apaga limpando também card/destaque do dono
    do arquivo. Devolve (apagadas, arquivadas)."""
    if not ids:
        return 0, 0
    com_ref_alheia: set[int] = set()
    for modelo in (Attempt, RevisaoEspacada):
        com_ref_alheia.update(
            qid for (qid,) in db.query(modelo.question_id)
            .filter(modelo.question_id.in_(ids),
                    modelo.owner_id != dono_arquivo).distinct().all())
    com_ref_alheia.update(
        qid for (qid,) in db.query(SimuladoQuestao.question_id)
        .join(Simulado, Simulado.id == SimuladoQuestao.simulado_id)
        .filter(SimuladoQuestao.question_id.in_(ids),
                Simulado.owner_id != dono_arquivo).distinct().all())
    refs = {str(i) for i in ids}
    com_ref_alheia.update(
        int(ref) for (ref,) in db.query(ItemRevisao.ref)
        .filter(ItemRevisao.tipo == "erro", ItemRevisao.ref.in_(refs),
                ItemRevisao.owner_id != dono_arquivo).distinct().all()
        if ref.isdigit())
    for (scope,) in (db.query(DestaqueTexto.scope)
                     .filter(DestaqueTexto.scope.like("q:%"),
                             DestaqueTexto.owner_id != dono_arquivo)
                     .distinct().all()):
        qid = _questao_do_scope(scope)  # S-422: zero a esquerda conta
        if qid is not None and qid in set(ids):
            com_ref_alheia.add(qid)
    # questão de outro dono pendurada neste arquivo também não apaga
    com_ref_alheia.update(
        qid for (qid,) in db.query(Question.id)
        .filter(Question.id.in_(ids),
                Question.owner_id != dono_arquivo).all())
    arquivar = [i for i in ids if i in com_ref_alheia]
    apagar = [i for i in ids if i not in com_ref_alheia]
    if arquivar:
        db.query(Question).filter(Question.id.in_(arquivar)).update(
            {Question.arquivada: True, Question.source_file_id: None},
            synchronize_session=False)
    if apagar:
        _delete_questions(db, apagar)
        db.query(ItemRevisao).filter(
            ItemRevisao.owner_id == dono_arquivo,
            ItemRevisao.tipo == "erro",
            ItemRevisao.ref.in_({str(i) for i in apagar}),
        ).delete(synchronize_session=False)
        # S-422: destaque do dono com zero a esquerda/sem sufixo
        # tambem sai junto (nao fica orfao da questao apagada).
        for destaque in db.query(DestaqueTexto).filter(
                DestaqueTexto.owner_id == dono_arquivo,
                DestaqueTexto.scope.like("q:%")).all():
            if _questao_do_scope(destaque.scope) in set(apagar):
                db.delete(destaque)
    return len(apagar), len(arquivar)


def _arquivo_gerenciavel(db: Session, file_id: int, dono: str) -> SourceFile:
    f = db.query(SourceFile).filter_by(id=file_id).first()
    if not f or (f.owner_id != dono and not (f.owner_id == OWNER and _eh_admin(db, dono))):
        raise HTTPException(404, "Arquivo não encontrado no seu banco.")
    return f

@app.delete("/imports/{file_id}")
def delete_import(file_id: _IdPath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Exclui o arquivo do seu banco junto com todas as questões dele."""
    f = _arquivo_gerenciavel(db, file_id, aluno)
    _limitar_uso_dono(_dono_cota(request, aluno), "import_apagar")  # S-050, 404 nao queima
    ids = [i for (i,) in db.query(Question.id).filter_by(source_file_id=f.id).all()]
    # S-245: questão usada por outra conta é arquivada, não apagada
    # junto com o histórico dela.
    n, arquivadas = _apagar_questoes_arquivo(db, ids, f.owner_id)
    # S-114 (M7): o arquivo fisico e gravado por digest — donos
    # diferentes com o mesmo conteudo compartilham o caminho. So
    # apaga do disco se nenhuma outra linha usa o mesmo stored_path,
    # senao o outro dono perde reprocessar/preview.
    outros = (db.query(func.count(SourceFile.id))
              .filter(SourceFile.stored_path == f.stored_path,
                      SourceFile.id != f.id).scalar() or 0)
    if not outros:
        try:
            Path(f.stored_path).unlink(missing_ok=True)
        except Exception:
            pass
    name = f.original_name
    db.delete(f)
    db.commit()
    msg = f"“{name}” excluído do acervo ({n} questões removidas)."
    if arquivadas:
        msg += (f" {arquivadas} questões usadas por outras contas foram "
                "arquivadas para não apagar o histórico delas.")
    return {"deleted_questions": n, "archived_questions": arquivadas,
            "message": msg}


@app.delete("/imports/{file_id}/sem-gabarito")
def delete_unanswered(file_id: _IdPath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Mantém o arquivo e apaga só as questões dele que vieram sem gabarito."""
    f = _arquivo_gerenciavel(db, file_id, aluno)
    _limitar_uso_dono(_dono_cota(request, aluno), "import_sem_gabarito")  # S-050
    ids = [i for (i,) in db.query(Question.id).filter(Question.source_file_id == f.id, _sem_gabarito_valido(), _flag_nao_afirmativa(Question.arquivada)).all()]
    # S-245: idem delete_import — histórico alheio arquiva, não apaga.
    n, arquivadas = _apagar_questoes_arquivo(db, ids, f.owner_id)
    left = db.query(func.count(Question.id)).filter_by(source_file_id=f.id).filter(_flag_nao_afirmativa(Question.arquivada)).scalar() or 0
    if left == 0:
        f.status = ImportStatus.needs_review
    db.commit()
    msg = f"{n} questões sem gabarito removidas de “{f.original_name}” ({left} continuam no acervo)."
    if arquivadas:
        msg += (f" {arquivadas} usadas por outras contas foram arquivadas "
                "para não apagar o histórico delas.")
    return {"deleted_questions": n, "archived_questions": arquivadas,
            "message": msg}

@app.post("/imports/{file_id}/parse", response_model=ImportOut)
async def reparse(file_id: _IdPath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    f = _arquivo_gerenciavel(db, file_id, aluno)
    permitir_ia = aluno.startswith("user:")  # P0.2: IA só logado
    if permitir_ia:
        _limitar_uso_dono(aluno, "importar_ia")  # S-018: reprocessar também gasta IA
    else:
        # S-031: visitante reprocessando em loop repetia extracao +
        # montagem do arquivo inteiro sem teto nenhum; id de visitante
        # e trocavel, entao a cota e pelo IP real, antes de extrair.
        _limitar_uso_dono(f"ip:{_ip_real(request)}", "reprocessar_visitante")
    await run_in_threadpool(_extract, f, permitir_ia)  # S-018: fora do event loop, igual à importação
    parsed = await run_in_threadpool(build_questions, db, f, permitir_ia)  # num "_gabarito", reaplica o gabarito
    return _import_out(f, parsed)

@app.get("/imports/{file_id}/preview")
def preview(file_id: _IdPath, request: Request, start: int = Query(0, ge=0, le=2147483646), chars: int = Query(3000, ge=0, le=20000), aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-049: conferir dono so pelo id (antes carregava a linha
    # inteira, extracted_text incluido); teto apos achar, 404
    # nao queima cota.
    f_id = db.query(SourceFile.id).filter(SourceFile.id == file_id, SourceFile.owner_id.in_(_owners(db, aluno))).scalar()
    if not f_id:
        raise HTTPException(404, "Arquivo não encontrado no seu banco.")
    _limitar_uso_dono(_dono_cota(request, aluno), "imports_preview")
    total, trecho = (db.query(func.coalesce(func.length(SourceFile.extracted_text), 0),
                              func.substring(SourceFile.extracted_text, start + 1, min(chars, 20000)))
                     .filter_by(id=f_id).one())
    return {"total_characters": total or 0, "text": trecho or ""}



@app.get("/attempts/resumo")
def resumo_tentativas(request: Request = None, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Ids respondidos e ids cuja última tentativa foi erro (modos só-erros / só-não-respondidas)."""
    # S-048: carrega todas as tentativas do dono sem LIMIT, sem teto;
    # visitante troca de id, cota pelo IP real (logado, pela conta;
    # chamada interna sem request, cota pelo dono). Front guarda
    # cache de 15 s, uso real bem abaixo do teto.
    dono_cota = aluno if aluno.startswith("user:") or request is None else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "tentativas_resumo")
    # S-604: CAST p/ texto — "false" legado nao vira acerto
    rows = (db.query(Attempt.question_id,
                     cast(Attempt.is_correct, String))
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None))
            .order_by(Attempt.created_at.asc(), Attempt.id.asc()).all())  # S-337: ultima pela data, nao pela chegada
    last: dict[int, bool] = {}
    for qid, ok in rows:
        ok = _bool_legado(ok)
        if ok is not None:
            last[qid] = ok
    return {"answered_ids": sorted(last), "error_ids": sorted(q for q, ok in last.items() if not ok)}


@app.delete("/attempts")
def limpar_progresso(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-050: varre tentativas/revisao/simulados do dono; acao rara
    _limitar_uso_dono(_dono_cota(request, aluno), "progresso_apagar")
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
async def enviar_mapa(request: Request, file: UploadFile = File(...), titulo: str = Form("", max_length=1000),
                      disciplina: str = Form("", max_length=500),  # S-140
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
    # S-022: mapa de até 15 MB gravado no banco sem teto de
    # quantidade enchia o banco; logado conta pela conta, visitante
    # pelo IP real (id do aparelho é trocável). Tipo inválido e
    # duplicado acima não queimam cota.
    _limitar_uso_dono(aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}", "mapa")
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
def listar_mapas(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-047: listagem sem teto nem LIMIT (bytes ja sao deferred, so
    # metadados); visitante troca de id, cota pelo IP real (logado,
    # pela conta). Front chama ao abrir o acervo.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "mapas_lista")
    mapas = (db.query(MapaMental).filter(MapaMental.owner_id == aluno)
             .order_by(MapaMental.id.desc()).all())
    return [_mapa_out(m) for m in mapas]


def _content_disposition(nome_original) -> str:
    # S-138 (L2): nome com emoji/fora do latin-1 estourava a
    # codificacao do cabecalho (500) com o arquivo integro no
    # banco. filename ASCII de reserva + filename* UTF-8
    # (RFC 5987) preservando o nome real.
    import unicodedata
    from urllib.parse import quote
    nome = "".join(c for c in (nome_original or "mapa")
                   if c not in '"\\/\r\n')[:120].strip() or "mapa"
    sem_acento = unicodedata.normalize("NFKD", nome)
    reserva = "".join(c for c in sem_acento
                      if ord(c) < 128 and c not in '"\\/;').strip()
    if reserva in ("", "."):
        reserva = "mapa"
    elif reserva.startswith("."):
        reserva = "mapa" + reserva
    return (f'inline; filename="{reserva}"; '
            f"filename*=UTF-8''{quote(nome, safe='')}")


@app.get("/mapas/{mapa_id}/arquivo")
def arquivo_mapa(mapa_id: _IdPath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-049: ate 15 MB em fluxo por chamada, sem teto; teto apos
    # achar o mapa, 404 nao queima cota.
    mapa = db.query(MapaMental).filter_by(id=mapa_id, owner_id=aluno).first()
    if not mapa:
        raise HTTPException(404, "Mapa não encontrado no seu acervo.")
    _limitar_uso_dono(_dono_cota(request, aluno), "mapa_arquivo")
    headers = {
        "Content-Disposition": _content_disposition(mapa.nome_original),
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
def excluir_mapa(mapa_id: _IdPath, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    mapa = db.query(MapaMental).filter_by(id=mapa_id, owner_id=aluno).first()
    if not mapa:
        raise HTTPException(404, "Mapa não encontrado no seu acervo.")
    _limitar_uso_dono(_dono_cota(request, aluno), "mapa_apagar")  # S-050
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
    # S-139: tetos generosos acima das truncagens do sync
    # (client_id/grupo 80, scope 160, rotulo 200, texto 4000,
    # contextos 80, nota 2000); dados 200000 preserva a recusa
    # do handler acima de 80000 sem truncar o desenho.
    client_id: str = _Field(max_length=500)
    grupo: str = _Field(default="", max_length=500)
    scope: str = _Field(max_length=1000)
    rotulo: str = _Field(default="", max_length=1000)
    inicio: int = 0
    fim: int = 0
    cor: str = _Field(default="amarelo", max_length=64)
    texto: str = _Field(default="", max_length=20000)
    contexto_antes: str = _Field(default="", max_length=1000)
    contexto_depois: str = _Field(default="", max_length=1000)
    nota: str = _Field(default="", max_length=10000)
    # barra "Comentários"; antigo sem tipo = destaque
    tipo: str = _Field(default="destaque", max_length=64)
    dados: str = _Field(default="", max_length=200000)  # JSON livre (geometria)
    atualizado_em: str = _Field(default="", max_length=64)  # ISO; o mais novo vence

    @_field_validator("inicio", "fim", mode="before")
    @classmethod
    def _posicao_sem_bool(cls, valor):
        # S-216: bool e subclasse de int; inicio/fim=true
        # viravam posicao 1 inventada gravada no sync. Bool
        # vale posicao invalida (-1) e o handler pula so o
        # item (padrao S-136/S-184), sem 422 no lote inteiro.
        return -1 if isinstance(valor, bool) else valor

class _DestaquesSyncIn(_BaseModel):
    # S-147: teto de 10x o limite do handler (413 acima de 2000,
    # preservado); sem ele lista gigante era parseada inteira.
    itens: list[_DestaqueIn] = _Field(default=[], max_length=20000)
    removidos: list[Annotated[str, _Field(max_length=500)]] = _Field(
        default=[], max_length=20000)

def _destaque_out(d: DestaqueTexto) -> dict:
    return {"client_id": d.client_id, "grupo": d.grupo or d.client_id, "scope": d.scope,
            "rotulo": d.rotulo or "", "inicio": d.inicio, "fim": d.fim, "cor": d.cor,
            "texto": d.texto or "", "contexto_antes": d.contexto_antes or "",
            "contexto_depois": d.contexto_depois or "", "nota": d.nota or "",
            "tipo": getattr(d, "tipo", None) or "destaque",
            "dados": getattr(d, "dados", None) or "",
            # S-460: aware nao sai "+00:00Z" (ISO invalido p/ o front)
            "atualizado_em": (_sem_tz(d.atualizado_em or d.criado_em).isoformat() + "Z"
                              if (d.atualizado_em or d.criado_em) else "")}

# S-023: teto total por dono alinhado ao GET (alem dele o destaque nem
# volta para a tela) + teto de novos por hora em _LIMITES_USO. Sem os
# dois, repetir o PUT gravava sem limite (visitante troca de id).
_MAX_DESTAQUES_DONO = 5000

@app.get("/destaques")
def listar_destaques(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-047: devolve ate 5000 destaques do dono sem teto; visitante
    # troca de id, cota pelo IP real (logado, pela conta). Front
    # chama 1x por carga da pagina.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "destaques_lista")
    linhas = (db.query(DestaqueTexto).filter(DestaqueTexto.owner_id == aluno)
              .order_by(DestaqueTexto.scope, DestaqueTexto.inicio).limit(_MAX_DESTAQUES_DONO).all())
    return {"itens": [_destaque_out(d) for d in linhas]}

@app.put("/destaques/sincronizar")
def sincronizar_destaques(data: _DestaquesSyncIn, request: Request,
                          aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    if len(data.itens) > 2000 or len(data.removidos) > 2000:
        raise HTTPException(413, "Destaques demais de uma vez. Sincronize em partes.")
    salvos = removidos = recusados = 0
    # Novo queima cota: logado pela conta, visitante pelo IP real
    # (id de visitante e trocavel, padrao S-021/S-022). Atualizar ou
    # remover nao queima. Recusado volta no retorno, sem 429: o front
    # reagenda o sync em 700 ms e 429 viraria martelada.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    def _destaque_client_id(valor) -> str:
        # S-420: truncar em 80 fazia ids longos distintos com o
        # mesmo prefixo colidirem na mesma linha (classe
        # S-266/S-303/S-413) e removidos apagava a linha do
        # prefixo. Hash mantem a coluna de 80 e a idempotencia
        # do reenvio/remocao pelo id original.
        import hashlib as _hashlib
        cid = str(valor or "").strip()
        return (_hashlib.sha256(cid.encode()).hexdigest()
                if len(cid) > 80 else cid)
    for client_id in data.removidos:
        removidos += (db.query(DestaqueTexto)
                      .filter(DestaqueTexto.owner_id == aluno,
                              DestaqueTexto.client_id == _destaque_client_id(client_id))
                      .delete(synchronize_session=False))
    total_dono = (db.query(func.count(DestaqueTexto.id))
                  .filter(DestaqueTexto.owner_id == aluno).scalar() or 0)
    vistos: set[str] = set()
    for item in data.itens:
        client_id = _destaque_client_id(item.client_id)
        scope = (item.scope or "").strip()[:160]
        texto = (item.texto or "")[:4000]
        dados = item.dados or ""
        # S-136: inicio/fim sao Integer (int4) no banco; posicao acima
        # do teto estourava no commit e derrubava o lote inteiro.
        # Pula so o item invalido, como os demais, sem 422 no sync todo.
        if (not client_id or not scope or not texto or item.fim <= item.inicio
                or item.inicio < 0 or item.fim > 2147483647
                or len(dados) > 80000):
            continue  # dados gigante não entra truncado (corromperia o desenho)
        if client_id in vistos:
            continue  # duplicado no mesmo lote nao duplica linha (S-023)
        vistos.add(client_id)
        existente = (db.query(DestaqueTexto)
                     .filter_by(owner_id=aluno, client_id=client_id).first())
        try:
            bruto = datetime.fromisoformat((item.atualizado_em or "").replace("Z", "+00:00"))
            # Converte para UTC de verdade: só apagar o fuso gravava
            # 22:00-03:00 como 22:00Z (3h no futuro) e travava o sync.
            if bruto.tzinfo is not None:
                from datetime import timezone as _tz
                bruto = bruto.astimezone(_tz.utc).replace(tzinfo=None)
            atualizado = min(bruto, datetime.utcnow() + timedelta(minutes=5))
        except (ValueError, OverflowError):
            # S-473: data extrema com fuso (0001...+14:00 /
            # 9999...-14:00) estoura a conversao p/ UTC com
            # OverflowError; vale data quebrada, igual ao S-333.
            # S-333: data quebrada virava agora e sobrescrevia a
            # versao mais nova do servidor; existente fica, novo entra.
            if existente:
                continue
            atualizado = datetime.utcnow()
        # S-449: atualizado_em aware (timestamptz) normaliza p/ UTC naive
        if existente and existente.atualizado_em and min(_sem_tz(existente.atualizado_em), datetime.utcnow() + timedelta(minutes=5)) > atualizado:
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
            if total_dono >= _MAX_DESTAQUES_DONO:
                recusados += 1
                continue
            try:
                _limitar_uso_dono(dono_cota, "destaque_novo")
            except HTTPException:
                recusados += 1
                continue
            db.add(DestaqueTexto(owner_id=aluno, client_id=client_id, **campos))
            total_dono += 1
        salvos += 1
    db.commit()
    return {"ok": True, "salvos": salvos, "removidos": removidos,
            "recusados": recusados}


@app.get("/revisao/hoje")
def revisao_hoje(request: Request, preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Revisão espaçada do dono: vencidas para revisar hoje (1/3/7/15 dias),
    total na fila e próxima data. Questões erradas antes desta versão entram
    na fila automaticamente pela última tentativa."""
    # S-046: montar a fila agrega tentativas/revisoes do dono sem
    # teto nenhum; visitante troca de id, cota pelo IP real
    # (logado, pela conta). Front chama a cada troca de tela, com
    # cache de 30s, uso real bem abaixo do teto.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "revisao_hoje")
    return revisao_svc.fila(db, aluno, preset=cockpit_svc.preset_efetivo(db, aluno, preset))


@app.get("/stats/assuntos")
def stats_assuntos(request: Request, fonte: str = Query("", max_length=40),
                   nivel: str = Query("", max_length=20),
                   preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Desempenho por disciplina e assunto, mais fracos primeiro (assuntos
    com menos de 5 tentativas marcados como poucos dados). Filtros opcionais
    fonte=oficial_fcc|inedita|material_john e nivel=medio|superior."""
    fonte = (fonte or "").strip().lower()
    nivel = (nivel or "").strip().lower()
    if fonte and fonte not in ("oficial", "oficial_fcc", "inedita", "material", "material_john"):
        raise HTTPException(400, "Fonte inválida: use oficial, inedita ou material.")
    if nivel and nivel not in ("medio", "superior"):
        raise HTTPException(400, "Nível inválido: use medio ou superior.")
    # S-046: agrega tentativas do dono por disciplina/assunto sem
    # teto nenhum; visitante troca de id, cota pelo IP real
    # (logado, pela conta), cobrada depois dos 400 de filtro.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "stats_assuntos")
    return revisao_svc.estatisticas_assuntos(db, aluno, fonte=fonte, nivel=nivel,
                                             preset=cockpit_svc.preset_efetivo(db, aluno, preset))


# ------------------------------------------- cockpit / Hoje / busca global
# Estrutura por tópico do edital: score explicável de dados reais, fila
# do dia dentro das 3h, nota por tópico, card de revisão de erro/grifo
# e busca em lei, anotações, questões, mapas e tópicos.
@app.get("/hoje")
def tela_hoje(request: Request,
              tz_offset_minutos: int = Query(-180, ge=-720, le=840),
              disciplina: str = Query("", max_length=120),
              preset: str = Query("", max_length=20),
              aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # P1.7: "hoje" é o dia do aluno (America/Fortaleza = -180), não o UTC
    # do servidor, que zerava as questões às 21h daqui.
    # disciplina = matéria de hoje da fonte única do front (cronograma
    # vigente/concurso/explorar); sem ela, vale a grade por dia da semana.
    # S-045: montar a fila agrega questoes/tentativas/revisoes do dono
    # sem LIMIT e nao tinha teto; visitante troca de id, cota pelo IP
    # real (logado, pela conta). Front so chama na abertura da tela.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "tela_hoje")
    _garantir_colunas_modelos()
    return cockpit_svc.hoje(db, aluno, tz_offset_minutos=tz_offset_minutos,
                            disciplina_do_dia=disciplina,
                            preset=cockpit_svc.preset_efetivo(db, aluno, preset))


@app.get("/cockpit/topicos")
def cockpit_topicos(request: Request, preset: str = Query("", max_length=20),
                    aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-045: score de todos os topicos agrega o acervo e as tentativas
    # do dono sem LIMIT e nao tinha teto; visitante troca de id, cota
    # pelo IP real (logado, pela conta). Front so chama na abertura.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "cockpit_topicos")
    _garantir_colunas_modelos()
    return cockpit_svc.listar_topicos(db, aluno, preset=preset)


@app.get("/cockpit/topico")
def cockpit_topico(request: Request, disciplina: str = Query(..., max_length=120),
                   topico: str = Query(..., max_length=160),
                   preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-045: detalhe do topico varre questoes/tentativas/leis do dono
    # sem LIMIT e nao tinha teto; visitante troca de id, cota pelo IP
    # real (logado, pela conta). Front chama a cada topico aberto.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "cockpit_topico")
    detalhe = cockpit_svc.detalhe_topico(db, aluno, disciplina, topico, preset=preset)
    if detalhe is None:
        raise HTTPException(404, "Tópico não encontrado no acervo.")
    return detalhe


class _NotaTopicoIn(_BaseModel):
    # S-139: handler trunca disciplina 120/topico 160; tetos
    # generosos evitam varrer texto gigante a cada pedido.
    disciplina: str = _Field(max_length=500)
    topico: str = _Field(max_length=500)
    texto: str = _Field(default="", max_length=20000)


@app.put("/cockpit/nota")
def cockpit_nota(data: _NotaTopicoIn, request: Request,
                 aluno: str = Depends(aluno_id),
                 db: Session = Depends(get_db)):
    # S-028: teto de notas NOVAS por hora (logado pela conta,
    # visitante pelo IP real, id trocavel). Atualizar nota existente
    # nao chama isto, nao queima cota.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    return cockpit_svc.salvar_nota(
        db, aluno, data.disciplina[:120], data.topico[:160], data.texto,
        autorizar_nova=lambda: _limitar_uso_dono(dono_cota, "nota_nova"))


class _ItemGrifoIn(_BaseModel):
    # S-139: idem _NotaTopicoIn (tetos generosos, uso real curto).
    ref: str = _Field(max_length=2000)
    titulo: str = _Field(default="", max_length=1000)
    disciplina: str = _Field(default="", max_length=500)
    topico: str = _Field(default="", max_length=500)


@app.post("/revisao/itens")
def criar_item_revisao(data: _ItemGrifoIn, request: Request,
                       aluno: str = Depends(aluno_id),
                       db: Session = Depends(get_db)):
    if not (data.ref or "").strip():
        raise HTTPException(400, "Grifo sem referência.")
    # S-028: teto de itens NOVOS por hora (logado pela conta,
    # visitante pelo IP real, id trocavel). Atualizar item existente
    # nao chama isto, nao queima cota.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    return cockpit_svc.criar_item_grifo(
        db, aluno, data.ref, data.titulo, data.disciplina, data.topico,
        autorizar_nova=lambda: _limitar_uso_dono(dono_cota, "item_revisao_novo"))


@app.post("/revisao/itens/{item_id}/concluir")
def concluir_item_revisao(item_id: _IdPath, request: Request, aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    if not db.query(ItemRevisao.id).filter_by(id=item_id, owner_id=aluno).scalar():
        raise HTTPException(404, "Item de revisão não encontrado.")
    _limitar_uso_dono(_dono_cota(request, aluno), "item_revisao_concluir")  # S-050
    item = cockpit_svc.concluir_item(db, aluno, item_id)
    if item is None:
        raise HTTPException(404, "Item de revisão não encontrado.")
    return item


@app.get("/busca")
def busca_global(request: Request, q: str = Query("", max_length=120),
                 preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-044: cada termo varre o acervo inteiro do dono + base (sem
    # LIMIT), sem teto nenhum; visitante troca de id, entao a cota
    # dele e pelo IP real (logado, pela conta). No front isto e so
    # fallback enquanto o indice local nao chegou (debounce 60 ms,
    # cache por termo): 600/h nao aperta a digitacao. Termo com
    # menos de 2 letras retorna vazio sem varrer, nao queima cota.
    if len((q or "").strip()) >= 2:
        dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
        _limitar_uso_dono(dono_cota, "busca_global")
    return cockpit_svc.busca(db, aluno, q, preset=preset)


@app.get("/busca/indice")
def busca_indice(request: Request, preset: str = Query("", max_length=20),
                 aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-044: montar o indice varre questoes/destaques/mapas/leis do
    # dono (cache de processo de 3 min por dono; dono novo = montagem
    # nova), sem teto nenhum; visitante troca de id, cota pelo IP
    # real (logado, pela conta). Front pre-carrega uma vez por
    # abertura: 60/h fica bem acima do uso real.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "busca_indice")
    return cockpit_svc.indice_busca(db, aluno, preset=preset)


# ------------------------------------------- sessões de estudo (cronômetro)
# O cronômetro avisa iniciar/encerrar e o servidor grava a sessão com a
# duração calculada aqui (não aceita duração pronta do aparelho).
# Idempotente por client_id. Ver services/sessoes_estudo.py p/ o contrato.
@app.post("/sessoes-estudo/iniciar")
def iniciar_sessao_estudo(data: SessaoEstudoIniciarIn, request: Request,
                          aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    # S-026: teto de sessoes NOVAS por hora (logado pela conta,
    # visitante pelo IP real, id trocavel). Retomada nao chama isto,
    # nao queima cota; cronometro legitimo abre poucas por hora.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    sessao, retomada = sessoes_svc.iniciar(
        db, aluno, client_id=data.client_id or "", tipo=data.tipo,
        disciplina=data.disciplina, topico=data.topico,
        meta_segundos=data.meta_segundos, iniciado_em=data.iniciado_em or "",
        autorizar_nova=lambda: _limitar_uso_dono(dono_cota, "sessao_nova"))
    return {**sessoes_svc.sessao_out(sessao), "retomada": retomada}

@app.post("/sessoes-estudo/{sessao_id}/encerrar")
def encerrar_sessao_estudo(sessao_id: _IdPath, data: SessaoEstudoEncerrarIn,
                           request: Request,
                           aluno: str = Depends(aluno_id),
                           db: Session = Depends(get_db)):
    if not db.query(SessaoEstudo.id).filter_by(id=sessao_id, owner_id=aluno).scalar():
        raise HTTPException(404, "Sessão de estudo não encontrada.")
    _limitar_uso_dono(_dono_cota(request, aluno), "sessao_estudo_encerrar")  # S-050
    sessao = sessoes_svc.encerrar(
        db, aluno, sessao_id, pausas_segundos=data.pausas_segundos,
        encerrado_em=data.encerrado_em or "", abandonada=data.abandonada)
    if sessao is None:
        raise HTTPException(404, "Sessão de estudo não encontrada.")
    return sessoes_svc.sessao_out(sessao)

@app.get("/sessoes-estudo/atual")
def sessao_estudo_atual(request: Request, aluno: str = Depends(aluno_id),
                        db: Session = Depends(get_db)):
    _limitar_uso_dono(_dono_cota(request, aluno), "sessao_estudo_atual")  # S-049
    sessao = sessoes_svc.atual(db, aluno)
    return {"sessao": sessoes_svc.sessao_out(sessao) if sessao else None}

@app.get("/sessoes-estudo/resumo")
def sessao_estudo_resumo(request: Request,
                         tz_offset_minutos: int = Query(-180, ge=-720, le=840),
                         aluno: str = Depends(aluno_id),
                         db: Session = Depends(get_db)):
    # S-049: resumo carrega todas as sessoes encerradas sem LIMIT
    _limitar_uso_dono(_dono_cota(request, aluno), "sessao_estudo_resumo")
    return sessoes_svc.resumo(db, aluno, tz_offset_minutos=tz_offset_minutos)

@app.get("/sessoes-estudo/historico")
def sessao_estudo_historico(request: Request,
                            limite: int = Query(30, ge=1, le=200),
                            aluno: str = Depends(aluno_id),
                            db: Session = Depends(get_db)):
    _limitar_uso_dono(_dono_cota(request, aluno), "sessao_estudo_historico")  # S-049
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
def criar_simulado(request: Request, data: SimuladoIn | None = None,
                   aluno: str = Depends(aluno_id),
                   db: Session = Depends(get_db)):
    """Inicia o simulado (ou retoma o que já está em andamento)."""
    # S-027: teto de simulados NOVOS por hora (logado pela conta,
    # visitante pelo IP real, id trocavel). Retomar nao chama isto,
    # nao queima cota; montar varre o acervo inteiro, entao a cota
    # e cobrada antes da montagem. Uso legitimo: poucos por hora.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    try:
        simulado, retomado = simulado_svc.criar(
            db, aluno, _owners(db, aluno),
            formato=("dpe-pb" if cockpit_svc.preset_efetivo(db, aluno) == "dpe-pb"
                     else "generico"),
            duracao_segundos=(data.duracao_segundos if data and data.duracao_segundos
                              else simulado_svc.DURACAO_PADRAO),
            autorizar_nova=lambda: _limitar_uso_dono(dono_cota, "simulado_novo"))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    out = simulado_svc.detalhe(db, simulado)
    out["retomado"] = retomado
    return out


@app.get("/simulados/atual")
def simulado_atual(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Simulado em andamento para retomar; se o tempo zerou, ele já vem
    entregue automaticamente (tempo_esgotado=true, com resultado)."""
    # S-049: detalhe de 60 questoes; front faz polling de 5 s na
    # tela de prova (~720/h), teto 3600/h fica bem acima do uso.
    _limitar_uso_dono(_dono_cota(request, aluno), "simulado_atual")
    simulado = simulado_svc.atual(db, aluno)
    if not simulado:
        return {"simulado": None}
    return {"simulado": simulado_svc.detalhe(db, simulado)}


@app.get("/simulados/historico")
def simulados_historico(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-049: resumo de ate 30 simulados, cada um relendo os itens
    _limitar_uso_dono(_dono_cota(request, aluno), "simulados_historico")
    return {"simulados": simulado_svc.historico(db, aluno)}


@app.get("/simulados/{simulado_id}")
def obter_simulado(simulado_id: _IdPath, request: Request, aluno: str = Depends(aluno_id),
                   db: Session = Depends(get_db)):
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    # S-049: detalhe completo; teto apos achar, 404 nao queima
    _limitar_uso_dono(_dono_cota(request, aluno), "simulado_detalhe")
    prazo = simulado_svc.prazo_efetivo(simulado)
    if simulado_svc._status_legado(simulado.status) == "em_andamento" \
            and prazo and datetime.utcnow() >= prazo:  # S-580
        simulado = simulado_svc.entregar(db, simulado, tempo_esgotado=True)
    return simulado_svc.detalhe(db, simulado)


@app.put("/simulados/{simulado_id}/questoes/{ordem}")
def responder_simulado(simulado_id: _IdPath, ordem: Annotated[int, _FPath(ge=1, le=2147483647)], data: SimuladoRespostaIn,
                       request: Request,
                       aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Salva (ou troca/desmarca) a resposta e a marcação de revisar.
    Sem feedback de acerto: a resposta só é conferida na entrega."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    if simulado_svc._status_legado(simulado.status) != "em_andamento":  # S-580
        raise HTTPException(409, "Este simulado já foi encerrado.")
    prazo = simulado_svc.prazo_efetivo(simulado)
    if prazo and datetime.utcnow() >= prazo:
        simulado_svc.entregar(db, simulado, tempo_esgotado=True)
        raise HTTPException(409, "O tempo do simulado acabou e ele foi entregue automaticamente.")
    item = (db.query(SimuladoQuestao)
            .filter_by(simulado_id=simulado.id, ordem=ordem).first())
    if not item:
        raise HTTPException(404, "Questão não encontrada neste simulado.")
    # S-050: front salva a cada clique (60 questoes com trocas);
    # 3600/h folga, loop de escrita nao. 404/409 nao queimam.
    _limitar_uso_dono(_dono_cota(request, aluno), "simulado_resposta")
    if data.resposta is not None:
        letra = data.resposta.strip().upper()
        if letra and letra not in tuple("ABCDE"):
            raise HTTPException(400, "Resposta inválida: use A, B, C, D, E ou vazio para desmarcar.")
        item.resposta = letra or None
    if data.marcada_revisar is not None:
        item.marcada_revisar = bool(data.marcada_revisar)
        marcada_out = bool(data.marcada_revisar)
    else:
        # S-677: marcada gravada "false" em texto lia True no
        # bool() cru ao salvar so a resposta; pelo CAST, so
        # afirmativo explicito marca (padrao S-617).
        marcada_out = _bool_legado(
            db.query(cast(SimuladoQuestao.marcada_revisar, String))
            .filter(SimuladoQuestao.id == item.id).scalar()) is True
    db.commit()
    return {"ordem": item.ordem, "resposta": item.resposta,
            "marcada_revisar": marcada_out}


@app.post("/simulados/{simulado_id}/entregar")
def entregar_simulado(simulado_id: _IdPath, request: Request, aluno: str = Depends(aluno_id),
                      db: Session = Depends(get_db)):
    """Entrega e corrige. Repetir a entrega devolve o mesmo resultado,
    sem duplicar tentativas. Prazo já zerado = tempo esgotado."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    if simulado_svc._status_legado(simulado.status) == "abandonado":  # S-580
        raise HTTPException(409, "Este simulado foi abandonado e não pode ser entregue.")
    # S-050: repetir a entrega remonta o detalhe completo sem teto
    _limitar_uso_dono(_dono_cota(request, aluno), "simulado_entregar")
    prazo = simulado_svc.prazo_efetivo(simulado)
    esgotado = bool(simulado_svc._status_legado(simulado.status)
                    == "em_andamento" and prazo  # S-580
                    and datetime.utcnow() >= prazo)
    simulado = simulado_svc.entregar(db, simulado, tempo_esgotado=esgotado)
    return simulado_svc.detalhe(db, simulado)


@app.post("/simulados/{simulado_id}/abandonar")
def abandonar_simulado(simulado_id: _IdPath, request: Request, aluno: str = Depends(aluno_id),
                       db: Session = Depends(get_db)):
    """Abandona sem registrar tentativa (a tela confirma antes)."""
    simulado = _simulado_do_dono(db, simulado_id, aluno)
    _limitar_uso_dono(_dono_cota(request, aluno), "simulado_abandonar")  # S-050
    if simulado_svc._status_legado(simulado.status) == "em_andamento":  # S-580
        simulado.status = "abandonado"
        db.commit()
    return {"ok": True,
            "status": simulado_svc._status_legado(simulado.status),
            "message": "Simulado abandonado. Nenhuma resposta foi registrada no seu progresso."}


@app.get("/stats", response_model=StatsOut)
def stats(request: Request, preset: str = Query("", max_length=20),
          aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-045: carrega todas as tentativas do dono (join com a questao,
    # sem LIMIT) corrigindo cada disciplina em Python, sem teto
    # nenhum; visitante troca de id, cota pelo IP real (logado, pela
    # conta). Front faz polling de 20 s com cache de 15 s (~180/h):
    # 1200/h fica bem acima do uso real sem deixar loop livre.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "estatisticas")
    donos = _owners(db, aluno)
    total_q = db.query(func.count(Question.id)).filter(Question.owner_id.in_(donos), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).scalar() or 0
    # só conta tentativas corrigíveis (is_correct não nulo), pela
    # disciplina efetiva (prefixo explícito do enunciado manda sobre o
    # subject gravado), igual à lista de Questões e a Disciplinas —
    # agrupar pelo subject fazia Estatísticas divergir das outras telas
    rows = (db.query(Question.subject, Question.topic, Question.statement,
                     cast(Attempt.is_correct, String))  # S-604
            .join(Attempt, Attempt.question_id == Question.id)
            # S-324: escopo de dono tambem na questao — attempt
            # cruzado (legado/sync) nao contamina a estatistica
            # com questao privada de outra conta (residual S-277).
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.owner_id.in_(donos), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada))
            .all())
    # apelidos antigos da mesma disciplina somam juntos ("Português" +
    # "Língua Portuguesa"), como nas outras telas
    agrupado: dict[str, list[int]] = {}
    for subject, topic, statement, is_correct in rows:
        is_correct = _bool_legado(is_correct)  # S-604
        if is_correct is None:
            continue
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
    # S-173 (L9): media sobre a MESMA populacao das tentativas acima
    # (corrigivel, fora de revisao, nao arquivada) — antes arquivada e
    # tentativa sem correcao puxavam a media sem entrar na contagem
    # S-604: media na mesma populacao provavel das contagens
    avg = (db.query(func.avg(Attempt.elapsed_seconds)).join(Question, Question.id == Attempt.question_id)
           .filter(Attempt.owner_id == aluno,
                   func.lower(func.trim(cast(Attempt.is_correct, String))).in_(
                       ("true", "1", "sim", "false", "0", "nao", "não")),
                   Question.owner_id.in_(donos), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).scalar() or 0)
    attempts = sum(v[0] for v in agrupado.values()); correct = sum(v[1] for v in agrupado.values())
    return StatsOut(total_questions=total_q, attempts=attempts, correct=correct, wrong=attempts - correct, avg_seconds=int(avg), by_subject=by)

def level_for(rate: int) -> str:
    # Vermelho: estudar mais · Amarelo: estudar um pouco menos · Verde: só revisar
    return "red" if rate >= 50 else "yellow" if rate >= 25 else "green"

@app.get("/errors", response_model=ErrorsOut)
def errors(request: Request, preset: str = Query("", max_length=20),
           aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-043: o quadro carrega todas as tentativas do dono (sem LIMIT),
    # corrige cada disciplina em Python e monta topicos + cadernos,
    # sem teto nenhum; visitante troca de id, entao a cota dele e pelo
    # IP real (logado, pela conta). Tela de abertura, nao polling:
    # uso real fica bem abaixo. Cobrado antes de carregar as tentativas.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "quadro_erros")
    preset = cockpit_svc.preset_efetivo(db, aluno, preset)
    # S-173 (L9): arquivada fora do quadro, igual a /stats e a lista —
    # historico preservado no banco, so nao conta como erro atual
    # S-324: escopo de dono tambem na questao — attempt cruzado
    # nao expoe enunciado privado de outra conta no quadro.
    rows = (db.query(Attempt.question_id, cast(Attempt.is_correct, String), Attempt.id, Question.subject, Question.topic, Question.statement, Question.source_question_number, Question.exam_board, Question.year, Question.orgao, Question.nivel, Question.fonte)  # S-604
            .join(Question, Question.id == Attempt.question_id)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.owner_id.in_(_owners(db, aluno)), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada))
            .order_by(Attempt.created_at.asc(), Attempt.id.asc()).all())  # S-337: ultima pela data, nao pela chegada
    topics: dict[tuple, list[int]] = {}
    qs: dict[int, dict] = {}
    for qid, ok, _aid, subject, topic, statement, num, exam_board, year, orgao, nivel, fonte in rows:
        ok = _bool_legado(ok)  # S-604
        if ok is None:
            continue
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

def filtros_prova(disciplina: str = Query("", max_length=120),
                  assunto: str = Query("", max_length=160),
                  banca: str = Query("", max_length=120),
                  ano: str = Query("", max_length=4),
                  orgao: str = Query("", max_length=160),
                  cargo: str = Query("", max_length=160),
                  nivel: str = Query("", max_length=20),
                  fonte: str = Query("", max_length=40),
                  subject: str = Query("", max_length=120),
                  topic: str = Query("", max_length=160),
                  exam_board: str = Query("", max_length=120),
                  year: str = Query("", max_length=4)) -> dict:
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
def list_questions(request: Request, filtros: dict = Depends(filtros_prova), preset: str = Query("", max_length=20),
                   aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-042: a lista carrega o acervo inteiro do dono + base (sem
    # LIMIT), corrige cada questao em Python e serializa tudo, sem
    # teto nenhum; visitante troca de id, entao a cota dele e pelo
    # IP real (logado, pela conta). O front cacheia por 60s, uso
    # real fica bem abaixo. Cobrado aqui: filtro invalido ja deu
    # 400 na dependencia, sem queimar cota.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "questoes_lista")
    q = db.query(Question).filter(Question.owner_id.in_(_owners(db, aluno)), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada))
    # disciplina filtra pela efetiva (prefixo explícito), não pelo subject
    # gravado: tira do SQL e aplica depois da correção abaixo
    _filtros_sql = {k: v for k, v in (filtros or {}).items() if k != "disciplina"}
    linhas = metadados.aplicar_filtros(q, _filtros_sql).order_by(Question.id.asc()).all()
    # Prefixo explícito do enunciado manda na disciplina (correção na
    # leitura, sem reescrever o banco): filtro por disciplina fica puro.
    for x in linhas:
        # S-630: nao-texto legado degrada p/ vazio antes do
        # pre-processamento (S-592 so cobria o schema).
        x.statement = curadoria.descontaminar_enunciado(
            _texto_legado(x.statement), _texto_legado(x.topic))
        for _opt in ("option_a", "option_b", "option_c", "option_d", "option_e"):
            setattr(x, _opt, curadoria.limpar_alternativa(
                _texto_legado(getattr(x, _opt))))
        # S-197: gabarito cru na lista — minuscula ("a") nunca
        # igualava a letra marcada e invalido ("F"/" "/alternativa
        # do gabarito vazia) saia como verdade, mesma classe do
        # S-182..S-196. So leitura: valida normaliza, invalida
        # sai None; questao continua na lista, dado nao muda.
        _letra = _texto_legado(x.correct_option).strip().upper()
        x.correct_option = _letra if _letra in tuple("ABCDE") and \
            _texto_legado(getattr(x, f"option_{_letra.lower()}")).strip() else None
        x.subject, x.topic = curadoria.corrigir_disciplina(
            _texto_legado(x.subject), _texto_legado(x.topic), x.statement)
    disc = (filtros or {}).get("disciplina") or ""
    if disc:
        alvo = curadoria.disciplina_canonica(disc)
        linhas = [x for x in linhas if curadoria.disciplina_canonica(x.subject) == alvo]
    if cockpit_svc.preset_efetivo(db, aluno, preset) == "dpe-pb":
        linhas = [x for x in linhas if not curadoria.fora_do_edital_dpe(x.subject)]
    return linhas


_CACHE_FACETAS: dict = {}


def _digital_facetas(db: Session, donos: tuple) -> tuple:
    # S-347 (padrao S-174): impressao digital barata do que as facetas
    # contam. Importar/apagar/arquivar/revisao e edicao de metadado
    # (comprimento) mudam a digital e o cache recalcula na hora, sem
    # esperar os 60 s; sem escrita, e um agregado so, bem mais barato
    # que as 9 contagens agrupadas.
    def _soma(coluna):
        return func.coalesce(func.sum(func.length(coluna)), 0)
    def _soma_flag(coluna):
        # S-715: CAST p/ inteiro lia flag legada em texto
        # ('true'/'false') como 0 no SQLite: virar a flag nao
        # mudava a digital e o cache servia contagem velha.
        return func.coalesce(func.sum(
            case((_flag_afirmativa(coluna), 1), else_=0)), 0)
    return db.query(
        func.count(Question.id), func.max(Question.id),
        func.coalesce(func.sum(Question.id), 0),
        func.coalesce(func.sum(func.coalesce(Question.year, 0)), 0),
        _soma_flag(Question.arquivada),
        _soma_flag(Question.needs_review),
        _soma(Question.subject), _soma(Question.topic),
        _soma(Question.exam_board), _soma(Question.orgao),
        _soma(Question.cargo), _soma(Question.nivel),
        _soma(Question.fonte), _soma(Question.statement),
    ).filter(Question.owner_id.in_(donos)).one()


@app.get("/questions/facetas")
def questions_facetas(request: Request, filtros: dict = Depends(filtros_prova), preset: str = Query("", max_length=20),
                      aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Valores distintos + contagem por filtro (disciplina, assunto, banca,
    ano, órgão, cargo, nível médio×superior, fonte oficial×inédita), total e
    ids do filtro atual — para a tela mostrar a contagem antes de começar.
    A contagem de cada dimensão reflete os OUTROS filtros ativos."""
    # Cache curto em memória: são 9 contagens agrupadas por chamada e a
    # tela pede a cada filtro; 60s segura a rajada. S-347: nada limpava
    # o cache (o comentario antigo prometia e nao fazia) e a contagem
    # ficava velha apos importar/apagar — a digital confere a cada
    # leitura e escrita recalcula na hora.
    import time as _time
    donos = tuple(sorted(_owners(db, aluno)))
    preset = cockpit_svc.preset_efetivo(db, aluno, preset)
    chave = (donos, preset, tuple(sorted((filtros or {}).items())))
    agora = _time.time()
    digital = _digital_facetas(db, donos)
    guardado = _CACHE_FACETAS.get(chave)
    if guardado and agora - guardado[0] < 60 and guardado[2] == digital:
        return guardado[1]
    # S-046: sao 9 contagens agrupadas por contagem de verdade, sem
    # teto nenhum; visitante troca de id e forca cache miss a cada
    # vez, entao a cota dele e pelo IP real (logado, pela conta) e
    # so e cobrada no miss (acerto de cache nao queima cota).
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "questoes_facetas")
    resultado = metadados.facetas(db, list(donos), filtros, preset=preset)
    if len(_CACHE_FACETAS) > 64:
        _CACHE_FACETAS.clear()
    _CACHE_FACETAS[chave] = (agora, resultado, digital)
    return resultado


@app.get("/questions/sessao", response_model=list[QuestionOut])
def questions_sessao(request: Request, filtros: dict = Depends(filtros_prova),
                     tamanho: int = Query(20, ge=0, le=5000),
                     embaralhar: bool = Query(True),
                     modo: str = Query("all", max_length=10),
                     preset: str = Query("", max_length=20),
                     aluno: str = Query("", max_length=64),
                     authorization: str = Header("", max_length=512),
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
    # S-046: varre id/enunciado/disciplina do acervo inteiro do
    # dono + base para dedupe antes de fatiar, sem teto nenhum;
    # visitante troca de id, cota pelo IP real (logado, pela
    # conta), cobrada depois do 400 de modo e antes de varrer.
    dono_cota = dono_sessao if dono_sessao.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "questoes_sessao")
    q = db.query(Question.id, Question.statement, Question.subject,
                 Question.correct_option, Question.option_a, Question.option_b,
                 Question.option_c, Question.option_d, Question.option_e).filter(Question.owner_id.in_(_owners(db, dono_sessao)), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada))
    # Dedupe por enunciado normalizado ANTES de fatiar: a mesma questão na
    # cópia pessoal e na base não entra duas vezes na sessão.
    _vistos: set = set(); ids = []
    _preset_sessao = cockpit_svc.preset_efetivo(db, dono_sessao, preset)
    _disc_sessao = (filtros or {}).get("disciplina") or ""
    _filtros_sql = {k: v for k, v in (filtros or {}).items() if k != "disciplina"}
    for _i, _st, _subj, _gab, *_opts in metadados.aplicar_filtros(q, _filtros_sql).order_by(Question.id.asc()).all():
        # S-185: sessao e para responder — so questao respondivel
        # (enunciado com texto, gabarito A-E, minuscula normaliza,
        # alternativa do gabarito com texto). Legada nunca
        # revalidada fora disso era impossivel de acertar, mesma
        # classe do S-182/S-183. A lista do acervo nao muda.
        # S-630: nao-texto legado vale vazio (fora da sessao),
        # sem derrubar a montagem inteira.
        _st, _subj = _texto_legado(_st), _texto_legado(_subj)
        _letra = _texto_legado(_gab).strip().upper()
        if not _st.strip() or _letra not in tuple("ABCDE") \
                or not _texto_legado(
                    _opts["ABCDE".index(_letra)]).strip():
            continue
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
        rows = (db.query(Attempt.question_id,
                         cast(Attempt.is_correct, String))  # S-604
                .filter(Attempt.owner_id == dono, Attempt.is_correct.isnot(None))
                .order_by(Attempt.created_at.asc(), Attempt.id.asc()).all())  # S-337: ultima pela data, nao pela chegada
        ultimo: dict[int, bool] = {}
        for qid, ok in rows:
            ok = _bool_legado(ok)
            if ok is not None:
                ultimo[qid] = ok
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
        # S-630: idem lista — nao-texto legado degrada p/ vazio.
        x.statement = curadoria.descontaminar_enunciado(
            _texto_legado(x.statement), _texto_legado(x.topic))
        for _opt in ("option_a", "option_b", "option_c", "option_d", "option_e"):
            setattr(x, _opt, curadoria.limpar_alternativa(
                _texto_legado(getattr(x, _opt))))
        x.correct_option = _texto_legado(
            x.correct_option).strip().upper()  # S-185
        x.subject, x.topic = curadoria.corrigir_disciplina(
            _texto_legado(x.subject), _texto_legado(x.topic), x.statement)
    return [por_id[i] for i in ids if i in por_id]


# ------------------------------------------------------------ curadoria do acervo
@app.post("/acervo/saneamento")
def acervo_saneamento(aplicar: bool = False, request: Request = None, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """aplicar=false: só simula e devolve o relatório. aplicar=true: grava.
    Limpa cabeçalho/rodapé, converte disciplinas para o edital, separa questões
    com problema e remove duplicatas (o histórico de respostas vai para a cópia que fica)."""
    # S-032: varre o acervo inteiro (questões + texto extraído de
    # todos os arquivos-fonte) a cada chamada, mesmo simulando, sem
    # teto nenhum; visitante troca de id, então a cota dele é pelo
    # IP real (logado, pela conta), cobrada antes de varrer.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "acervo_pesado")
    return saneamento.sanear(db, OWNER if _eh_admin(db, aluno) else aluno, aplicar)


@app.get("/acervo/classificacao")
def acervo_classificacao(aluno: str = Depends(aluno_id),
                         db: Session = Depends(get_db)):
    """Último relatório de classificação — só o dono do acervo (admin).

    GET nunca dispara classificação nem escrita (P0 v17.17j): sem
    relatório guardado, responde que não há, sem expor IDs/amostra."""
    if not _eh_admin(db, aluno):
        raise HTTPException(403, "Só o dono do acervo pode ver o relatório de classificação.")
    _limitar_uso_dono(aluno, "classificacao_leitura")  # S-051; 403 nao queima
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
    # S-032: mesma varredura pesada da base inteira, mesmo teto do
    # saneamento (pela conta admin; o 403 acima não queima cota).
    _limitar_uso_dono(aluno, "acervo_pesado")
    from .services import classificacao as _classificacao
    rel = _classificacao.executar(db, aplicar=aplicar, owners=[OWNER])
    rel.pop("amostra", None)
    return rel


@app.get("/acervo/problemas")
def acervo_problemas(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # S-048: devolve todas as questoes em revisao com enunciado,
    # alternativas e comentario, sem LIMIT nem teto; visitante troca
    # de id, cota pelo IP real (logado, pela conta). Front chama 1x
    # ao abrir a Curadoria.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "acervo_problemas")
    owners = _owners(db, aluno)
    qs = db.query(Question).filter(Question.owner_id.in_(owners), _flag_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).order_by(Question.id).all()
    nomes = dict(db.query(SourceFile.id, SourceFile.original_name).filter(SourceFile.owner_id.in_(owners)).all())
    # S-189: sem_gabarito so e falso com gabarito valido (A-E,
    # minuscula normaliza, alternativa do gabarito com texto).
    # Gabarito invalido ("F"/" "/alternativa vazia) aparecia como
    # se tivesse gabarito e a curadoria de 1 clique nao era
    # oferecida; o dado gravado nao muda.
    def _linha(q):
        # S-643: nao-texto legado (BLOB/int) degrada so o campo
        # p/ vazio (padrao S-630); o .strip() cru e o JSON
        # derrubavam a fila inteira por uma linha suja.
        alternativas = {letra_alt: _texto_legado(texto_alt)
                        for letra_alt, texto_alt
                        in curadoria.opcoes_de(q).items()}
        letra = _texto_legado(q.correct_option).strip().upper()
        gabarito = letra if letra in tuple("ABCDE") and \
            alternativas.get(letra, "").strip() else None
        numero = q.source_question_number
        return dict(id=q.id,
                    source_file_id=q.source_file_id
                    if isinstance(q.source_file_id, int)
                    and not isinstance(q.source_file_id, bool) else None,
                    arquivo=_texto_legado(
                        nomes.get(q.source_file_id, "")),
                    numero=numero if isinstance(numero, str)
                    else str(numero) if isinstance(numero, int)
                    and not isinstance(numero, bool) else None,
                    disciplina=_texto_legado(q.subject),
                    motivos=_texto_legado(q.review_reasons),
                    enunciado=_texto_legado(q.statement),
                    alternativas=alternativas, gabarito=gabarito,
                    sem_gabarito=gabarito is None,
                    comentario=_texto_legado(q.explanation))
    return [_linha(q) for q in qs]


@app.post("/acervo/problemas/{question_id}/gabarito")
def marcar_gabarito(question_id: _IdPath, data: GabaritoIn, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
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
    # S-051: escrita+commit em loop sem teto; logado pela conta,
    # visitante pelo IP real (id trocavel). 400/404 nao queimam.
    _limitar_uso_dono(_dono_cota(request, aluno), "gabarito_curadoria")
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
def disciplinas(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Disciplinas do edital na ordem oficial, inclusive as que ainda não têm questões."""
    # S-047: varre subject+enunciado do acervo inteiro do dono sem
    # teto; visitante troca de id, cota pelo IP real (logado, pela
    # conta). Front chama na abertura da tela.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "disciplinas_lista")
    # disciplina efetiva (prefixo explícito), igual a Questões/Disciplinas:
    # contar pelo subject gravado divergia das outras telas
    cont: dict[str, int] = {}
    for _subj, _st in db.query(Question.subject, Question.statement).filter(
            Question.owner_id.in_(_owners(db, aluno)), _flag_nao_afirmativa(Question.needs_review), _flag_nao_afirmativa(Question.arquivada)).all():
        _efetiva, _ = curadoria.corrigir_disciplina(_subj, "", _st)
        _chave = curadoria.disciplina_canonica(_efetiva)
        cont[_chave] = cont.get(_chave, 0) + 1
    if cockpit_svc.preset_efetivo(db, aluno) != "dpe-pb" and not banco_svc.acervo_visivel(db, aluno):
        # Ciclo 53: generica ve as disciplinas do proprio banco.
        return [dict(disciplina=d, questoes=n, grupo_vulneravel=False, bloco="")
                for d, n in sorted(cont.items())]
    return [dict(disciplina=d, questoes=cont.get(d, 0), grupo_vulneravel=d in curadoria.GRUPOS_VULNERAVEIS,
                 bloco="Conhecimentos Gerais" if i < 3 else "Conhecimentos Específicos" if i < 13 else "")
            for i, d in enumerate(curadoria.TODAS)]

def _autorizar_tentativa_nova(aluno: str, request: Request):
    # S-024: teto de tentativas NOVAS por hora (logado pela conta,
    # visitante pelo IP real, id trocavel). Duplicada/recusada nao
    # chama isto, nao queima cota. False vira recusada com motivo:
    # o aparelho mantem a resposta e sobe depois, sem perder nada.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    def _autorizar() -> bool:
        try:
            _limitar_uso_dono(dono_cota, "tentativa_nova")
            return True
        except HTTPException:
            return False
    return _autorizar


@app.post("/attempts")
def save_attempt(data: AttemptIn, request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    # Idempotente quando vem client_id (resposta que nasceu offline ou
    # reenvio após falha de rede): nunca duplica tentativa/revisão.
    resultado = offline_svc.registrar_resposta(
        db, aluno, data.model_dump(),
        autorizar_nova=_autorizar_tentativa_nova(aluno, request))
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
def offline_pacote(request: Request,
                   disciplina: str = Query("", max_length=120),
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
    # S-041: montar o pacote carrega todas as questoes do dono,
    # serializa o pacote inteiro (ate ~12 MB) e nao tinha teto
    # nenhum; visitante trocando o id do aparelho escapava de cota
    # por dono. Teto por hora (logado pela conta, visitante pelo IP
    # real), cobrado depois do 400 acima e antes de montar.
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    _limitar_uso_dono(dono_cota, "offline_pacote")
    try:
        return offline_svc.montar_pacote(db, _owners(db, aluno), disciplina.strip(), nivel_norm,
                                        preset=cockpit_svc.preset_efetivo(db, aluno, preset))
    except ValueError as exc:
        raise HTTPException(413, str(exc))


@app.post("/attempts/sincronizar")
def sincronizar_respostas(data: SincronizarIn, request: Request,
                          aluno: str = Depends(aluno_id),
                          db: Session = Depends(get_db)):
    """Fila de respostas offline do aparelho, em lote e idempotente:
    sincronizar duas vezes não duplica progresso nem revisão espaçada.
    Recusadas voltam com o motivo e ficam guardadas no aparelho."""
    try:
        return offline_svc.sincronizar(
            db, aluno, [r.model_dump() for r in data.respostas],
            autorizar_nova=_autorizar_tentativa_nova(aluno, request))
    except ValueError as exc:
        db.rollback()
        raise HTTPException(413, str(exc))


# ---------------- banco pessoal de questões ----------------
@app.get("/banco/status")
def banco_status(request: Request, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Banco do usuário: novo começa zerado; acervo base é opcional."""
    # S-049: 2 contagens sobre o acervo, sem teto
    _limitar_uso_dono(_dono_cota(request, aluno), "banco_status")
    return banco_svc.status(db, aluno)


@app.post("/banco/ativar-base")
def banco_ativar_base(request: Request, aluno: str = Depends(aluno_id),
                      db: Session = Depends(get_db)):
    """Adiciona o acervo base gratuito ao banco pessoal (um toque).
    S-039: teto de ativacoes novas (logado pela conta, visitante pelo
    IP real); repetir ja ativado nao queima cota."""
    dono_cota = aluno if aluno.startswith("user:") else f"ip:{_ip_real(request)}"
    try:
        return banco_svc.ativar_base(
            db, aluno,
            autorizar_nova=lambda: _limitar_uso_dono(dono_cota, "banco_base_novo"))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))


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

def _dono_opcional(db: Session, aluno: str = "", authorization: str = "") -> str:
    """Dono para rotas da Lei seca: logado = conta; visitante com id
    valido = aluno:<id>; sem identificacao = sem-dono (nenhum direito
    ao acervo, nenhuma lei propria). Token invalido nao concede nada."""
    token = ""
    auth = (authorization or "").strip()
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
    if token:
        user = auth_svc.usuario_do_token(db, token)
        return f"user:{user.id}" if user else "sem-dono"
    import re as _re2
    if _re2.fullmatch(r"[A-Za-z0-9_-]{8,64}", aluno or ""):
        return "aluno:" + aluno
    return "sem-dono"

def _legal_row_dono(db: Session, dono: str, key: str):
    """Lei visivel para o dono: a propria primeiro; a do acervo base
    so com direito (ciclo 52). Conta nova nao ve lei do acervo."""
    canonica = _CHAVE_CANONICA.get(key, key)
    if dono != "sem-dono":
        propria = db.query(LegalText).filter_by(owner_id=dono, key=canonica).first()
        if propria is not None:
            return propria
        # lei propria tem chave unica fora do catalogo: busca crua
        propria = db.query(LegalText).filter_by(owner_id=dono, key=key).first()
        if propria is not None:
            return propria
    if banco_svc.acervo_visivel(db, dono):
        return _legal_row(db, key)
    return None

def _refresh_legal(db: Session, entry: dict, url: str | None = None) -> LegalText:
    row = _legal_row(db, entry["key"])
    target = url or (row.url if row and row.url else entry["url"])
    if not target:
        raise HTTPException(400, "Esta norma não tem endereço oficial cadastrado. Informe o link ou cole o texto.")
    # S-346: LegalText.url e String(500); url oficial longa (schema
    # aceita 2048) baixava e so quebrava no commit do Postgres (500).
    # Truncar quebraria o endereco: recusa amigavel antes de baixar.
    if len(target) > 500:
        raise HTTPException(400, "Link longo demais para guardar (máximo de 500 caracteres). Use o endereço oficial direto da norma, sem parâmetros extras.")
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
        # S-412: antiga truncada nao autoriza trocar por download
        # ainda menor sem o marcador: pior que a copia guardada.
        nova_completa = bool(marker and lei_seca.marker_present(marker, text))
        if not antiga_truncada or not nova_completa:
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

# S-020: refresh AUTOMATICO (GET publico e gerar questoes) com cooldown
# e single-flight por norma. Sem isso, copia vencida/ausente + fonte
# oficial fora do ar = cada visitante repetia o download que acabou de
# falhar (ate 20s por fonte reserva), prendendo thread e martelando o
# site oficial. A tentativa e registrada ANTES de baixar; quem chega
# durante o download espera e, ao acordar, cai no cooldown em vez de
# baixar de novo. Refresh manual do dono (POST /refresh, PUT) chama
# _refresh_legal direto, sem cooldown.
import threading as _threading
import time as _time_mod
_REFRESH_COOLDOWN_S = 300
_refresh_automatico_em: dict[str, float] = {}
_refresh_locks: dict[str, _threading.Lock] = {}
_refresh_locks_guard = _threading.Lock()

def _refresh_legal_automatico(db: Session, entry: dict) -> LegalText:
    chave = _CHAVE_CANONICA.get(entry["key"], entry["key"])
    with _refresh_locks_guard:
        lock = _refresh_locks.setdefault(chave, _threading.Lock())
    with lock:
        agora = _time_mod.time()
        if agora - _refresh_automatico_em.get(chave, 0.0) < _REFRESH_COOLDOWN_S:
            raise HTTPException(502, "Não consegui baixar o texto oficial agora. Tente de novo em instantes.")
        _refresh_automatico_em[chave] = agora
        return _refresh_legal(db, entry)

@app.get("/lei-seca")
def legal_catalog(request: Request, aluno: str = Query("", max_length=64),
                  authorization: str = Header("", max_length=512),
                  db: Session = Depends(get_db)):
    # S-048: carrega as linhas de LegalText inteiras (content nao e
    # deferred) so para listar o catalogo, sem teto. Rota publica
    # compartilhada, sem aluno: cota pelo IP real para todo mundo.
    # Front chama ao abrir a tela da Lei seca.
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "lei_seca_catalogo")
    dono = _dono_opcional(db, aluno, authorization)
    out = []
    # Leis proprias do usuario (ciclo 52): sempre as dele, agrupadas
    # pela disciplina que ele cadastrou.
    if dono != "sem-dono":
        proprias = (db.query(LegalText).filter_by(owner_id=dono)
                    .order_by(LegalText.id.asc()).all())
        grupos: dict[str, list] = {}
        for r in proprias:
            grupos.setdefault((r.disciplina or "").strip() or "Minhas leis", []).append({
                "key": r.key, "title": (r.titulo or r.key), "url": r.url,
                "note": "Lei cadastrada por voce", "downloaded": bool(r.content),
                "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
                "propria": True})
        for disciplina, topics in grupos.items():
            out.append({"group": "Minhas leis", "subject": disciplina, "topics": topics})
    if not banco_svc.acervo_visivel(db, dono):
        # Conta nova/visitante: nenhuma lei do acervo (catalogo DPE).
        return out
    rows = {r.key: r for r in db.query(LegalText).filter_by(owner_id=OWNER).all()}
    for g in lei_seca.CATALOG:
        # S-399: cf88-b compartilha a linha da cf88 (_legal_row);
        # procurar rows["cf88-b"] cru dizia nao baixada com a CF
        # guardada. Mesma chave canonica da leitura.
        out.append({"group": g["group"], "subject": g["subject"], "topics": [
            {**t, "url": (rows[_CHAVE_CANONICA.get(t["key"], t["key"])].url
                          if _CHAVE_CANONICA.get(t["key"], t["key"]) in rows
                          and rows[_CHAVE_CANONICA.get(t["key"], t["key"])].url
                          else t["url"]),
             "downloaded": _CHAVE_CANONICA.get(t["key"], t["key"]) in rows
             and bool(rows[_CHAVE_CANONICA.get(t["key"], t["key"])].content),
             "fetched_at": (rows[_CHAVE_CANONICA.get(t["key"], t["key"])].fetched_at.isoformat()
                            if _CHAVE_CANONICA.get(t["key"], t["key"]) in rows
                            and rows[_CHAVE_CANONICA.get(t["key"], t["key"])].fetched_at
                            else None)}
            for t in g["topics"]]})
    return out

@app.post("/lei-seca", status_code=201)
def legal_create_own(data: LeiPropriaIn, aluno: str = Depends(aluno_id),
                     db: Session = Depends(get_db)):
    """Cadastra lei propria do usuario (ciclo 52): titulo + texto
    colado ou link oficial. Fica so na conta dele."""
    texto = (data.texto or "").strip()
    url = (data.url or "").strip()
    if not texto and not url:
        raise HTTPException(400, "Cole o texto da lei ou informe o link oficial.")
    if url and not url.lower().startswith(("https://", "http://")):
        raise HTTPException(400, "Link invalido: use o endereco oficial da norma.")
    if not texto and url:
        try:
            texto = lei_seca.fetch_law_text(url, "", "propria")
        except Exception:
            raise HTTPException(502, "Nao consegui baixar o texto desse link. Cole o texto da lei.")
    import uuid as _uuid
    chave = "propria-" + _uuid.uuid4().hex[:16]
    row = LegalText(owner_id=aluno, key=chave, url=url or None,
                    content=texto, titulo=data.titulo.strip(),
                    disciplina=(data.disciplina or "").strip())
    db.add(row); db.commit(); db.refresh(row)
    return {"key": row.key, "title": row.titulo, "url": row.url,
            "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None,
            "text": _sanitizar_texto_lei(row.content), "warning": ""}


@app.get("/lei-seca/{key}")
def legal_text(key: _ChavePath, request: Request, aluno: str = Query("", max_length=64),
               authorization: str = Header("", max_length=512),
               db: Session = Depends(get_db)):
    dono = _dono_opcional(db, aluno, authorization)
    entry = lei_seca.find_entry(key)
    if not entry:
        # lei propria do usuario (fora do catalogo do acervo)
        row_propria = _legal_row_dono(db, dono, key)
        if row_propria is None or not row_propria.content:
            raise HTTPException(404, "Norma não encontrada no catálogo.")
        _limitar_uso_dono(f"ip:{_ip_real(request)}", "lei_seca_texto")
        return {"key": key, "title": row_propria.titulo or key, "url": row_propria.url,
                "fetched_at": row_propria.fetched_at.isoformat() if row_propria.fetched_at else None,
                "text": _sanitizar_texto_lei(row_propria.content), "warning": ""}
    if not banco_svc.acervo_visivel(db, dono):
        # lei do catalogo com o mesmo nome cadastrada pelo usuario vale
        row_propria = _legal_row_dono(db, dono, key)
        if row_propria is not None and row_propria.content and row_propria.owner_id == dono:
            _limitar_uso_dono(f"ip:{_ip_real(request)}", "lei_seca_texto")
            return {"key": key, "title": row_propria.titulo or entry["title"], "url": row_propria.url,
                    "fetched_at": row_propria.fetched_at.isoformat() if row_propria.fetched_at else None,
                    "text": _sanitizar_texto_lei(row_propria.content), "warning": ""}
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    # S-048: sanitiza e devolve o texto integral da norma a cada
    # chamada, sem teto (o cooldown do S-020 so freia o download da
    # fonte oficial, nao a entrega da copia guardada). Rota publica
    # compartilhada, sem aluno: cota pelo IP real para todo mundo,
    # cobrada so depois de achar a norma (404 nao queima cota).
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "lei_seca_texto")
    row = _legal_row(db, key)
    warning = ""
    # cópia guardada cortada (ex.: CF sem o art. 250) é tratada como vencida e baixa de novo
    truncated = bool(row and row.content and entry.get("url") and (
        (entry.get("marker") and not lei_seca.marker_present(entry["marker"], row.content))
        or lei_seca.texto_quebrado(row.content) or "Art." not in row.content
        or lei_seca.texto_fragmentado(row.content)
        or lei_seca.texto_com_historico(row.content)
        or lei_seca.texto_com_residuo(row.content)))
    # S-411: fetched_at NULL (legado) derrubava a comparacao (500)
    # S-450: fetched_at aware (timestamptz) normaliza p/ UTC naive
    stale = row is None or not row.content or truncated or (row.url and row.fetched_at and _sem_tz(row.fetched_at) < datetime.utcnow() - timedelta(days=STALE_DAYS))
    if stale and (entry["url"] or (row and row.url)):
        try:
            row = _refresh_legal_automatico(db, entry)  # S-020: cooldown/single-flight
        except HTTPException as exc:
            if not row or not row.content:
                raise
            warning = "Mostrando a cópia guardada neste servidor; a fonte oficial não respondeu agora."
    if not row or not row.content:
        raise HTTPException(404, "Ainda não há texto desta norma. Informe o link oficial ou cole o texto.")
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None, "text": _sanitizar_texto_lei(row.content), "warning": warning}

@app.post("/lei-seca/{key}/refresh")
def legal_refresh(key: _ChavePath, user: User = Depends(_exigir_login), db: Session = Depends(get_db)):
    # P0.2: baixar a lei de novo força download no servidor e muda o texto
    # compartilhado — só o dono do acervo (mesma regra do PUT /lei-seca).
    if not _eh_admin(db, f"user:{user.id}"):
        raise HTTPException(403, "Atualizar o texto oficial da lei é só para o dono do acervo.")
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    # S-051: cada refresh forca download externo; teto pela conta
    # admin (403/404 acima nao queimam).
    _limitar_uso(user, "lei_refresh")
    row = _refresh_legal(db, entry)
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": _sanitizar_texto_lei(row.content), "warning": ""}

def _lei_para_questoes(db: Session, key: str, data: GerarQuestoesIn, dono: str = ""):
    entry = lei_seca.find_entry(key)
    if not entry:
        row = _legal_row_dono(db, dono, key) if dono else None
        if row is None or not row.content:
            raise HTTPException(404, "Norma não encontrada no catálogo.")
        if not data.articles.strip():
            raise HTTPException(400, "Selecione ao menos um artigo para gerar questões.")
        return {"key": key, "title": row.titulo or key, "url": row.url}, row
    if dono and not banco_svc.acervo_visivel(db, dono):
        row_propria = _legal_row_dono(db, dono, key)
        if row_propria is None or row_propria.owner_id != dono:
            raise HTTPException(404, "Norma não encontrada no catálogo.")
        if not data.articles.strip():
            raise HTTPException(400, "Selecione ao menos um artigo para gerar questões.")
        return entry, row_propria
    row = _legal_row(db, key)
    truncated = bool(row and row.content and entry.get("url") and (
        (entry.get("marker") and not lei_seca.marker_present(entry["marker"], row.content))
        or lei_seca.texto_quebrado(row.content) or "Art." not in row.content
        or lei_seca.texto_fragmentado(row.content)
        or lei_seca.texto_com_historico(row.content)
        or lei_seca.texto_com_residuo(row.content)))
    if (row is None or not row.content or truncated) and (entry["url"] or (row and row.url)):
        row = _refresh_legal_automatico(db, entry)  # S-020: cooldown/single-flight
    if not row or not row.content:
        raise HTTPException(404, "Ainda não há texto desta norma. Abra a lei primeiro.")
    if not data.articles.strip():
        raise HTTPException(400, "Selecione ao menos um artigo para gerar questões.")
    return entry, row


def _assunto_da_lei(key: str) -> str:
    for grupo in lei_seca.CATALOG:
        for topico in grupo.get("topics", []):
            if topico.get("key") == key:
                return grupo.get("subject") or "Não classificada"
    return "Não classificada"


def _salvar_geradas_no_banco(db: Session, user_id: int, key: str,
                             titulo: str, questions: list,
                             fonte: str) -> int:
    """S-124 (ordem John 21:28): questao gerada na Lei seca salva
    tambem no banco da conta, fonte gerada_ia/gerada_spider (selo
    proprio, nunca oficial, fora da estatistica de oficiais).
    Dedup por enunciado normalizado na conta: gerar de novo/cache
    nao duplica. Gabarito so o validado contra o trecho."""
    import hashlib as _hashlib
    import re as _re
    dono = f"user:{user_id}"
    # S-334: chave era o enunciado normalizado cortado em 160;
    # questoes distintas com o mesmo prefixo colidiam e a segunda
    # sumia. Hash do enunciado inteiro.
    def _chave(enunciado):
        return _hashlib.sha256(
            _re.sub(r"\W+", "", (enunciado or "").lower()).encode()).hexdigest()
    existentes = {
        _chave(st)
        for (st,) in db.query(Question.statement).filter(
            Question.owner_id == dono,
            Question.fonte.in_(("gerada_ia", "gerada_spider"))).all()}
    def _texto(valor) -> str:
        # S-210: campo nao-texto vale vazio; str() gravava o repr
        # "['...']"/"{...}" como questao gerada no banco da conta.
        return valor.strip() if isinstance(valor, str) else ""

    novas = 0
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        enunciado = _texto(q.get("statement"))
        chave = _chave(enunciado)
        opts = q.get("options")
        if not isinstance(opts, dict):
            opts = {}
        resposta = _texto(q.get("answer")).upper()
        if (not enunciado or chave in existentes
                or resposta not in ("A", "B", "C", "D", "E")
                or any(not _texto(opts.get(L)) for L in "ABCDE")):
            continue
        existentes.add(chave)
        artigo = _texto(q.get("artigo"))
        # S-346: topic e String(160) e titulo+artigo da IA/Spider sem
        # teto estourava a coluna no Postgres (500 ao salvar). Artigo
        # que cabe fica inteiro (titulo encurta); artigo gigante corta
        # so no rotulo — inteiro segue em legal_basis (Text).
        if artigo and len(artigo) <= 157:
            titulo_curto = (titulo or "")[:157 - len(artigo)].rstrip()
            topico = f"{titulo_curto} — {artigo}" if titulo_curto else artigo
        else:
            topico = (f"{titulo} — {artigo}" if artigo
                      else titulo or "")[:160].rstrip()
        db.add(Question(
            owner_id=dono, subject=_assunto_da_lei(key),
            topic=topico,
            exam_board="", fonte=fonte, statement=enunciado,
            option_a=_texto(opts["A"]), option_b=_texto(opts["B"]),
            option_c=_texto(opts["C"]), option_d=_texto(opts["D"]),
            option_e=_texto(opts["E"]), correct_option=resposta,
            explanation=_texto(q.get("explanation")),
            legal_basis=artigo,
            # IA comum passa pela conferencia cega; Spider, pela
            # validacao deterministica do trecho (honesto: nao verificado)
            answer_verified=(fonte == "gerada_ia"),
            needs_review=False, arquivada=False))
        novas += 1
    if novas:
        db.commit()
    return novas


@app.post("/lei-seca/{key}/questoes")
async def legal_generate_questions(key: _ChavePath, data: GerarQuestoesIn,
                                   user: User = Depends(_exigir_login),
                                   db: Session = Depends(get_db)):
    """Questões inéditas geradas só dos artigos selecionados (treino separado, fora do acervo)."""
    _limitar_uso(user, "gerar_questoes")  # P0.2: IA só logado, com teto
    entry, row = _lei_para_questoes(db, key, data, dono=f"user:{user.id}")
    try:
        resultado = await run_in_threadpool(
            questoes_geradas.generate, entry["title"], row.content,
            data.articles, data.quantidade, None, data.novo)
        resultado["salvas_no_banco"] = _salvar_geradas_no_banco(
            db, user.id, key, entry["title"],
            resultado.get("questions") or [], "gerada_ia")
        return resultado
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Não consegui gerar as questões agora: {exc}")


@app.post("/lei-seca/{key}/questoes/banco")
def legal_bank_questions(key: _ChavePath, data: GerarQuestoesIn, request: Request,
                         aluno: str = Query("", max_length=64),
                         authorization: str = Header("", max_length=512),
                         db: Session = Depends(get_db)):
    if not banco_svc.acervo_visivel(db, _dono_opcional(db, aluno, authorization)):
        raise HTTPException(403, "Conta nova comeca zerada: cadastre suas proprias questoes e leis.")
    """Banco do Spider: questões pré-geradas e etiquetadas por artigo.
    Instantâneo, sem IA. Só entrega questão do artigo/trecho selecionado;
    se faltar, avisa quantas faltam para completar por IA."""
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    if not data.articles.strip():
        raise HTTPException(400, "Selecione ao menos um artigo para buscar no banco.")
    # S-051: rota publica varrendo o banco de ineditas sem teto;
    # cota pelo IP real (404/400 acima nao queimam).
    _limitar_uso_dono(f"ip:{_ip_real(request)}", "questoes_banco")
    try:
        return banco_spider.buscar(key, data.articles, data.quantidade, data.excluir_ids)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/lei-seca/{key}/questoes/stream")
def legal_generate_questions_stream(key: _ChavePath, data: GerarQuestoesIn,
                                    user: User = Depends(_exigir_login),
                                    db: Session = Depends(get_db)):
    """Mesma geração, em streaming NDJSON: cada questão chega assim que
    fica pronta, sem esperar o lote inteiro (era 1-3min de espera)."""
    import json as _json
    _limitar_uso(user, "gerar_questoes")  # P0.2: IA só logado, com teto
    entry, row = _lei_para_questoes(db, key, data, dono=f"user:{user.id}")
    titulo, conteudo = entry["title"], row.content

    def eventos():
        # S-124: pulso a cada 10s enquanto a IA trabalha — stream mudo
        # por 40s+ morria em proxy/restart e a tela mostrava generico
        # sem causa. Se a IA estiver no limite (429) e nada tiver sido
        # entregue, o banco de ineditas dos MESMOS artigos entra como
        # reserva honesta (rotulado), nunca questao de outro artigo.
        import queue as _queue
        import threading as _threading
        fila: _queue.Queue = _queue.Queue()

        def produzir():
            try:
                for evento in questoes_geradas.generate_stream(
                        titulo, conteudo, data.articles, data.quantidade,
                        novo=data.novo):
                    fila.put(evento)
            except Exception as exc:
                fila.put({"tipo": "erro", "detail": str(exc)})
            finally:
                fila.put(None)

        _threading.Thread(target=produzir, daemon=True).start()
        entregues = 0
        coletadas: list = []
        fonte_fim = ""
        while True:
            try:
                evento = fila.get(timeout=10)
            except _queue.Empty:
                yield _json.dumps({"tipo": "pulso"}, ensure_ascii=False) + "\n"
                continue
            if evento is None:
                break
            if evento.get("tipo") == "questao":
                entregues += 1
                coletadas.append(evento.get("question"))
            if evento.get("tipo") == "fim":
                fonte_fim = evento.get("fonte") or ""
            if (evento.get("tipo") == "erro" and entregues == 0
                    and ("429" in evento.get("detail", "")
                         or "limite" in evento.get("detail", "").lower())):
                try:
                    reserva = banco_spider.buscar(
                        key, data.articles, data.quantidade, [])
                except Exception:
                    reserva = None
                if reserva and reserva.get("questions"):
                    for q in reserva["questions"]:
                        yield _json.dumps({"tipo": "questao", "question": q},
                                          ensure_ascii=False) + "\n"
                    yield _json.dumps(
                        {"tipo": "fim", "labels": reserva.get("labels", []),
                         "missing": [], "provider": "banco-spider",
                         "fonte": "banco", "pedidas": data.quantidade,
                         "entregues": len(reserva["questions"]),
                         "aviso": ("A IA está no limite da camada grátis agora; "
                                   "trouxe estas do banco de inéditas dos "
                                   "mesmos artigos. Toque em Gerar novas "
                                   "daqui a 1 minuto para a IA tentar de novo."),
                         "cache": False}, ensure_ascii=False) + "\n"
                    continue
            yield _json.dumps(evento, ensure_ascii=False) + "\n"
        if coletadas and fonte_fim != "banco":
            try:
                from .database import SessionLocal as _SL
                _db = _SL()
                try:
                    _salvar_geradas_no_banco(
                        _db, user.id, key, titulo, coletadas, "gerada_ia")
                finally:
                    _db.close()
            except Exception:
                pass  # salvar no banco nunca derruba a entrega na tela

    return StreamingResponse(eventos(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store",
                                      "X-Accel-Buffering": "no"})


# S-124 (ordem John 2026-12-23 21:26): Spider como gerador DENTRO do
# espaco de questoes da Lei seca, igual as ineditas: selecionar
# artigos -> pedir N -> fila (AgentTask type=question com trecho
# exato/lei/conta/quantidade) -> Spider processa pela API de agentes
# existente (claim/respond com a chave spider, na vistoria de 5 em
# 5 min) -> questoes validadas contra o trecho no servidor e
# entregues no mesmo espaco (flashcard automatico da sessao).
# So a conta admin (John) pede; visitante/outros seguem a IA comum.
_SPIDER_GERADOR_SENDER = "site-spider-gerador"


def _spider_pedido(tarefa) -> dict:
    """Pedido gravado no body da tarefa; JSON que nao e objeto
    (lista/texto/numero legado) vale pedido vazio, nunca 500."""
    import json as _json
    try:
        pedido = _json.loads(tarefa.body or "{}")
    except Exception:
        pedido = {}
    return pedido if isinstance(pedido, dict) else {}


def _spider_quantidade(pedido: dict) -> int:
    # S-462: quantidade texto ("5") estourava as comparacoes do
    # _validar/aviso; normaliza p/ inteiro no teto da criacao (20).
    bruto = pedido.get("quantidade", 0)
    if isinstance(bruto, bool):
        return 0
    try:
        return max(0, min(int(str(bruto).strip()), 20))
    except (TypeError, ValueError):
        return 0


def _spider_pedido_out(db: Session, tarefa) -> dict:
    import json as _json
    pedido = _spider_pedido(tarefa)
    quantidade = _spider_quantidade(pedido)
    # S-618: status gravado com caixa/espaco (" Done ") nao
    # casava o mapa e a entrega nunca aparecia (estado cru,
    # questions vazias); normaliza igual aos agents (S-605).
    _status = tarefa.status.strip().lower() \
        if isinstance(tarefa.status, str) else ""
    estado = {"pending": "enviado", "claimed": "gerando",
              "done": "pronto", "blocked": "erro",
              "failed": "erro"}.get(_status, _status)
    out = {"task_id": tarefa.id, "estado": estado,
           "lei": pedido.get("lei", ""), "titulo": pedido.get("titulo", ""),
           "articles": pedido.get("articles", ""),
           "quantidade": quantidade,
           "labels": pedido.get("labels", []),
           "missing": pedido.get("missing", []),
           "questions": [], "aviso": "", "erro": ""}
    if estado == "enviado":
        out["aviso"] = ("Pedido enviado ao Spider. Ele acorda na vistoria "
                        "de 5 em 5 minutos e gera só do trecho selecionado; "
                        "pode fechar e voltar que o pedido fica guardado.")
    elif estado == "gerando":
        out["aviso"] = "O Spider pegou o pedido e está gerando as questões do trecho."
    elif estado == "erro":
        out["erro"] = ("O Spider não conseguiu fechar este pedido. "
                       "Peça de novo ou use a IA comum/banco de inéditas.")
    elif estado == "pronto":
        from .agents import AgentResponse
        entrega = (db.query(AgentResponse)
                   .filter(AgentResponse.task_id == tarefa.id,
                           AgentResponse.kind == "entrega")
                   .order_by(AgentResponse.id.desc()).first())
        try:
            dados = _json.loads(entrega.body if entrega else "{}")
        except Exception:
            dados = {}
        brutas = dados.get("questions") if isinstance(dados, dict) else []
        validas: list[dict] = []
        _trecho = pedido.get("trecho", "")
        _labels = pedido.get("labels", [])
        questoes_geradas._validar(
            brutas or [], validas, set(), quantidade or 20,
            trecho=_trecho if isinstance(_trecho, str) else "",
            labels=_labels if isinstance(_labels, list) else [])
        import random as _random
        rng = _random.Random(tarefa.id)
        out["questions"] = [questoes_geradas._balancear(q, i, rng)
                            for i, q in enumerate(validas)]
        out["entregues"] = len(validas)
        if validas and pedido.get("user_id"):
            out["salvas_no_banco"] = _salvar_geradas_no_banco(
                db, pedido["user_id"], pedido.get("lei", ""),
                pedido.get("titulo", ""), validas, "gerada_spider")
        if len(validas) < quantidade:
            out["aviso"] = (f"O Spider entregou {len(validas)} de "
                            f"{quantidade} questões válidas "
                            "do trecho (as demais foram descartadas na "
                            "validação). Peça de novo para completar.")
        if not validas:
            out["estado"] = "erro"
            out["erro"] = ("O Spider respondeu, mas nenhuma questão passou "
                           "na validação do trecho. Peça de novo.")
    return out


@app.post("/lei-seca/{key}/questoes/spider", status_code=201)
def legal_spider_pedir(key: _ChavePath, data: GerarQuestoesIn,
                       user: User = Depends(_exigir_login),
                       db: Session = Depends(get_db)):
    """Enfileira geração Spider dos artigos selecionados (só admin)."""
    import json as _json
    import uuid as _uuid
    if not _eh_admin(db, f"user:{user.id}"):
        raise HTTPException(
            403, "A geração pelo Spider é só da conta do dono do acervo. "
                 "Use a IA comum ou o banco de inéditas.")
    _limitar_uso(user, "gerar_questoes")
    entry, row = _lei_para_questoes(db, key, data, dono=f"user:{user.id}")
    if not (1 <= data.quantidade <= 20):
        raise HTTPException(400, "Quantidade inválida: escolha 5, 10 ou 20.")
    try:
        trecho, labels, missing = questoes_geradas.extract_selected(
            row.content, data.articles)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if not trecho.strip():
        raise HTTPException(
            400, f"Não encontrei os artigos selecionados neste texto "
                 f"({', '.join(missing) or data.articles}).")
    if len(trecho) > 90000:
        raise HTTPException(
            400, "Artigos demais para gerar de uma vez. Selecione menos "
                 "artigos ou trechos menores.")
    from .agents import AgentTask, _garantir as _garantir_agentes
    _garantir_agentes(db)
    pedido = {"kind": "gerar_questoes_lei", "user_id": user.id,
              "lei": key, "titulo": entry["title"],
              "articles": data.articles, "quantidade": data.quantidade,
              "labels": labels, "missing": missing, "trecho": trecho,
              "instrucao": ("Gere exatamente a quantidade pedida de "
                            "questões inéditas padrão FCC SOMENTE sobre "
                            "o trecho, 5 alternativas A-E, uma correta, "
                            "explanation citando lei/artigo do trecho sem "
                            "citar letra. Responda na entrega (result=done) "
                            "APENAS JSON: {\"questions\":[{\"statement\":"
                            "\"...\",\"options\":{\"A\":\"...\",\"B\":"
                            "\"...\",\"C\":\"...\",\"D\":\"...\","
                            "\"E\":\"...\"},\"answer\":\"A\","
                            "\"explanation\":\"...\",\"artigo\":"
                            "\"art. 5º\"}]}")}
    tarefa = AgentTask(
        sender=_SPIDER_GERADOR_SENDER,
        idempotency_key=f"spider-gerador-{_uuid.uuid4().hex}",
        type="question", priority="high", status="pending",
        title=f"Gerar {data.quantidade} questões Spider: {entry['title']} "
              f"({data.articles})"[:300],
        body=_json.dumps(pedido, ensure_ascii=False))
    db.add(tarefa)
    db.commit()
    db.refresh(tarefa)
    return _spider_pedido_out(db, tarefa)


@app.get("/lei-seca/questoes/spider/{task_id}")
def legal_spider_status(task_id: _IdPath,
                        user: User = Depends(_exigir_login),
                        db: Session = Depends(get_db)):
    """Estado honesto do pedido Spider (só quem pediu lê)."""
    import json as _json
    from .agents import AgentTask, _expirar, _garantir as _garantir_agentes
    _garantir_agentes(db)
    # S-265: sem expirar, claim morto ficava "gerando" para sempre
    # nesta tela (so as rotas /agents expiravam o lease).
    _expirar(db)
    tarefa = db.get(AgentTask, task_id)
    if not tarefa or tarefa.sender != _SPIDER_GERADOR_SENDER:
        raise HTTPException(404, "Pedido não encontrado.")
    pedido = _spider_pedido(tarefa)  # S-462: nao-objeto = vazio
    if pedido.get("user_id") != user.id:
        raise HTTPException(404, "Pedido não encontrado.")
    return _spider_pedido_out(db, tarefa)


@app.put("/lei-seca/{key}")
def legal_set_source(key: _ChavePath, data: LegalSource, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    if not _eh_admin(db, aluno):
        raise HTTPException(403, "O texto oficial da lei é compartilhado e só pode ser alterado pelo dono do acervo.")
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    # S-346: url > 500 nao cabe em LegalText.url (String(500)) e o
    # Postgres recusava com 500; truncar quebraria o endereco.
    if data.url and len(data.url) > 500:
        raise HTTPException(400, "Link longo demais para guardar (máximo de 500 caracteres). Use o endereço oficial direto da norma, sem parâmetros extras.")
    # SSRF: url gravada junto com texto colado também passa pela allowlist
    # (ela vira o alvo do próximo refresh).
    if data.url and not lei_seca.host_ok(data.url):
        raise HTTPException(400, "Use um link https de site oficial (planalto.gov.br, al.pb.gov.br…).")
    # S-051: grava texto sem limite / dispara refresh em loop sem
    # teto; cota pela conta admin (403/404/400 nao queimam).
    _limitar_uso_dono(aluno, "lei_fonte")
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
