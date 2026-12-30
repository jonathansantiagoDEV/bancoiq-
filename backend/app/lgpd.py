"""LGPD (item 4): exportar os dados da conta e excluir a conta.

Regras que este módulo NÃO quebra:
- Só a própria conta autenticada (Bearer válido): nenhum id de usuário
  vem do cliente; o dono é sempre ``user:<id>`` da sessão.
- O acervo base compartilhado (owner ``local-dev``) e os dados de
  outras contas/visitantes nunca são exportados nem apagados.
- Senha (hash), tokens de sessão e tokens de recuperação nunca saem
  na exportação.
- Exclusão é uma transação só: ou apaga tudo o que é da conta, ou
  nada (rollback). Confirmação forte: digitar EXCLUIR + senha atual;
  conta Google verificada (que pode não ter senha conhecida) pode
  confirmar digitando o e-mail da conta no lugar da senha.
- Questão pessoal que, por algum motivo, esteja referenciada por
  dados de OUTRA pessoa não é apagada (apagá-la destruiria dado
  alheio): ela é desvinculada (owner ``conta-excluida``) e contada
  na resposta. No isolamento normal isso é zero.
"""
import base64
import enum
import json
import math
import time
from pathlib import Path
from collections import deque
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from .database import get_db
from .models import (
    Attempt, AuthSession, BancoUsuario, ClassificacaoBackup,
    CronogramaProgresso, CronometroEstado, DestaqueTexto, EstadoConta,
    ItemRevisao, LegalText, LocalClaim, MapaMental, NotaTopico,
    PasswordResetToken, Question, RevisaoEspacada, SessaoEstudo,
    Simulado, SimuladoQuestao, SourceFile, User,
)
from .mcp_connector import McpAudit, McpKey
from .services import auth as auth_svc

router = APIRouter(tags=["lgpd"])

OWNER_BASE = "local-dev"          # acervo compartilhado: intocado
OWNER_EXCLUIDO = "conta-excluida"  # desvinculo do caso raro acima

# Tabelas pessoais chaveadas por owner_id = "user:<id>".
# (nome na exportação, modelo) — Question/SourceFile/LegalText entram
# aqui também, mas só as linhas do próprio dono; as da base, não.
_TABELAS_DONO = [
    ("tentativas", Attempt),
    ("revisao_espacada", RevisaoEspacada),
    ("cronograma_progresso", CronogramaProgresso),
    ("cronometro_estado", CronometroEstado),
    ("estado_conta", EstadoConta),
    ("mapas_mentais", MapaMental),
    ("destaques_texto", DestaqueTexto),
    ("notas_topico", NotaTopico),
    ("itens_revisao", ItemRevisao),
    ("sessoes_estudo", SessaoEstudo),
    ("banco_usuario", BancoUsuario),
    ("questoes_pessoais", Question),
    ("arquivos_importados", SourceFile),
    ("textos_legais_pessoais", LegalText),
    ("classificacao_backup", ClassificacaoBackup),
]

# Nunca exportar, mesmo sendo da conta.
_CAMPOS_OCULTOS = {"password_hash", "token_hash", "stored_path",
                   "salt", "key_hash"}  # S-118: segredo MCP nunca sai
# Campos de texto que guardam JSON: exportar já interpretados.
_CAMPOS_JSON = {"concurso_json", "valor_json", "estado_json", "datas",
                "composicao"}


def _usuario_atual(authorization: str = Header("", max_length=512),
                   db: Session = Depends(get_db)) -> User:
    # Mesmo critério do main.usuario_atual, sem importar o main
    # (evita import circular: o main é quem inclui este router).
    cab = (authorization or "").strip()
    token = cab[7:].strip() if cab.lower().startswith("bearer ") else ""
    user = auth_svc.usuario_do_token(db, token)
    if not user:
        raise HTTPException(
            401, "Sua sessão expirou. Entre de novo para continuar.")
    return user


def _valor(v):
    # S-508: float nao-finito legado sai null, nunca NaN/Infinity
    # cru (JSON invalido no arquivo exportado).
    # S-607: idem aninhado — 1e999 gravado vira Infinity pelo
    # parse_float (o S-508 so saneou a constante) dentro do
    # objeto/lista do campo JSON e saia cru; recursao sanea so
    # o valor sujo, sem apagar o resto do campo.
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, datetime):
        return v.isoformat() + "Z"
    if isinstance(v, enum.Enum):
        return v.value
    if isinstance(v, (bytes, bytearray)):
        return {"base64": base64.b64encode(bytes(v)).decode("ascii")}
    if isinstance(v, dict):
        return {k: _valor(item) for k, item in v.items()}
    if isinstance(v, (list, tuple)):
        return [_valor(item) for item in v]
    return v


def _linha(obj) -> dict:
    saida = {}
    for col in obj.__table__.columns:
        if col.name in _CAMPOS_OCULTOS:
            continue
        v = getattr(obj, col.name)
        if col.name in _CAMPOS_JSON and isinstance(v, str) and v:
            try:
                # S-508: constante suja legada vira null na leitura
                # (classe S-496/S-499); sem isso a exportacao saia
                # com NaN/Infinity crus e nao abria em JSON.parse.
                v = json.loads(v, parse_constant=lambda _c: None)
            except Exception:
                pass  # texto livre: exporta como está
        saida[col.name] = _valor(v)
    return saida


def _tabela_existe(db: Session, modelo) -> bool:
    # S-118: mcp_keys/mcp_audit nascem no 1o uso do conector;
    # conta que nunca usou nao pode quebrar exportar/excluir.
    from sqlalchemy import inspect as _inspect
    try:
        return _inspect(db.bind).has_table(modelo.__tablename__)
    except Exception:
        return False


def _linhas_dono(db: Session, modelo, dono: str) -> list:
    q = db.query(modelo).filter(modelo.owner_id == dono)
    if hasattr(modelo, "id"):
        q = q.order_by(modelo.id)
    return q.all()


# S-246: pedido Spider-gerador da Lei seca guarda user_id + trecho
# exato no body da AgentTask (sender site-spider-gerador) e a
# entrega na AgentResponse. Sem isto, exportar nao trazia o pedido
# e excluir deixava dado pessoal orfao (com reuso de id, o pedido
# podia aparecer para conta nova). Tarefa de outro sender
# (mengao/spider) nunca entra: so o pedido da propria conta.
_SPIDER_GERADOR_SENDER = "site-spider-gerador"


def _pedidos_spider(db: Session, user_id: int) -> list:
    from .agents import AgentTask
    if not _tabela_existe(db, AgentTask):
        return []
    # S-260: pre-filtro no SQL pelo user_id gravado no body
    # (formato do json.dumps do pedido) — sem ele, exportar/
    # contar/excluir carregava o trecho (ate 90 mil caracteres)
    # de TODAS as contas e filtrava em Python. Candidato que so
    # cita o padrao no trecho cai na conferencia exata abaixo.
    from sqlalchemy import or_ as _or
    padroes = [f'%"user_id": {user_id},%', f'%"user_id": {user_id}}}%',
               f'%"user_id":{user_id},%', f'%"user_id":{user_id}}}%',
               f'%"user_id": "{user_id}"%', f'%"user_id":"{user_id}"%']
    pedidos = []
    for tarefa in (db.query(AgentTask)
                   .filter(AgentTask.sender == _SPIDER_GERADOR_SENDER,
                           _or(*[AgentTask.body.like(p)
                                 for p in padroes]))
                   .order_by(AgentTask.id).all()):
        try:
            corpo = json.loads(tarefa.body or "{}",
                               parse_constant=lambda _c: None)  # S-508
        except Exception:
            continue
        dono = corpo.get("user_id") if isinstance(corpo, dict) else None
        if isinstance(dono, bool):
            continue
        if dono == user_id or (isinstance(dono, str)
                               and dono.strip().isdigit()
                               and int(dono.strip()) == user_id):
            pedidos.append(tarefa)
    return pedidos


def _pedido_spider_out(db: Session, tarefa) -> dict:
    from .agents import AgentResponse
    item = _linha(tarefa)
    try:
        corpo = json.loads(tarefa.body or "{}",
                           parse_constant=lambda _c: None)  # S-508
    except Exception:
        corpo = {}
    if isinstance(corpo, dict):
        item["pedido"] = _valor(corpo)  # S-607: 1e999 nao sai cru
    item["respostas"] = []
    if _tabela_existe(db, AgentResponse):
        item["respostas"] = [
            _linha(r) for r in db.query(AgentResponse)
            .filter(AgentResponse.task_id == tarefa.id)
            .order_by(AgentResponse.id).all()]
    return item


# S-059: a exportacao monta a conta inteira (15 tabelas +
# simulados + JSON indentado) e nao tinha teto nenhum: conta
# logada em loop forcava banco/CPU sem parar. Uso legitimo e
# baixar uma vez; 10/h por conta nao aperta ninguem. Limitador
# local (o main inclui este router; importar o main seria
# circular), com teto de chaves do dict no padrao S-034/S-038
# para enxurrada de contas nao deixar entrada guardada p/ sempre.
_EXPORTACOES_POR_HORA = 10
_EXPORTACAO_MAX_CHAVES = 10000
_exportacoes_recentes: dict = {}


def _limitar_exportacao(user_id: int) -> None:
    agora = time.time()
    fila = _exportacoes_recentes.setdefault(user_id, deque())
    while fila and fila[0] < agora - 3600:
        fila.popleft()
    if len(fila) >= _EXPORTACOES_POR_HORA:
        raise HTTPException(
            429, "Voce ja baixou seus dados varias vezes na "
                 "ultima hora. Espere um pouco e tente de novo.")
    fila.append(agora)
    if len(_exportacoes_recentes) > _EXPORTACAO_MAX_CHAVES:
        for chave in list(_exportacoes_recentes):
            outra = _exportacoes_recentes[chave]
            while outra and outra[0] < agora - 3600:
                outra.popleft()
            if not outra:
                del _exportacoes_recentes[chave]
        if len(_exportacoes_recentes) > _EXPORTACAO_MAX_CHAVES:
            alvo = int(_EXPORTACAO_MAX_CHAVES * 0.9)
            ordenadas = sorted(
                _exportacoes_recentes,
                key=lambda c: (
                    len(_exportacoes_recentes[c]) >= _EXPORTACOES_POR_HORA,
                    _exportacoes_recentes[c][-1]
                    if _exportacoes_recentes[c] else 0.0))
            for chave in ordenadas[:len(_exportacoes_recentes) - alvo]:
                del _exportacoes_recentes[chave]


def _donos(db: Session, user: User) -> list[str]:
    """Donos da conta: user:<id> + aluno:<id> vinculados (S-304)."""
    vinculados = [local_id for (local_id,) in
                  db.query(LocalClaim.local_id)
                  .filter(LocalClaim.user_id == user.id).all()]
    return [f"user:{user.id}", *vinculados]


@router.get("/auth/meus-dados")
def exportar_meus_dados(user: User = Depends(_usuario_atual),
                        db: Session = Depends(get_db)):
    """Download JSON com tudo o que é da conta (LGPD, art. 18).

    S-123 (M6): sai em fluxo, linha a linha (yield_per), no mesmo
    formato editalize-meus-dados/1 — antes montava a conta inteira
    em memoria (.all() + dict + json indentado, 3 copias) e conta
    grande derrubava o processo para todo mundo.
    """
    _limitar_exportacao(user.id)  # S-059
    # S-304: dado sob aluno:<id> vinculado e da conta (o claim ja
    # bloqueia outra conta); exportar so user:<id> escondia o que
    # foi gravado deslogado no aparelho vinculado.
    donos = _donos(db, user)

    def _q_dono(modelo):
        q = db.query(modelo).filter(modelo.owner_id.in_(donos))
        return q.order_by(modelo.id) if hasattr(modelo, "id") else q

    def _q_user(modelo):
        return (db.query(modelo).filter(modelo.user_id == user.id)
                .order_by(modelo.id))

    contagens = {nome: _q_dono(m).count() for nome, m in _TABELAS_DONO}
    contagens["simulados"] = _q_dono(Simulado).count()
    contagens["sessoes_login"] = _q_user(AuthSession).count()
    contagens["vinculos_aparelho"] = _q_user(LocalClaim).count()
    for nome, modelo in (("chaves_mcp", McpKey),
                         ("auditoria_mcp", McpAudit)):
        contagens[nome] = (_q_user(modelo).count()
                           if _tabela_existe(db, modelo) else 0)
    contagens["pedidos_spider"] = len(_pedidos_spider(db, user.id))
    conta = _linha(user)  # password_hash ja fica de fora
    exportado_em = datetime.utcnow().isoformat() + "Z"

    def _linhas_json(query, transforma=_linha):
        primeiro = True
        for obj in query.yield_per(500):
            yield ("" if primeiro else ",") + json.dumps(
                transforma(obj), ensure_ascii=False)
            primeiro = False

    def _fluxo():
        yield ('{"formato": "editalize-meus-dados/1", '
               f'"exportado_em": {json.dumps(exportado_em)}, '
               f'"conta": {json.dumps(conta, ensure_ascii=False)}, '
               f'"contagens": {json.dumps(contagens)}, "dados": {{')
        primeiro = True
        for nome, modelo in _TABELAS_DONO:
            yield ("" if primeiro else ",") + f'"{nome}": ['
            primeiro = False
            yield from _linhas_json(_q_dono(modelo))
            yield "]"
        yield ',"simulados": ['
        primeiro_sim = True
        for sim in _q_dono(Simulado).yield_per(100):
            item = _linha(sim)
            item["questoes"] = [
                _linha(sq) for sq in
                db.query(SimuladoQuestao)
                .filter(SimuladoQuestao.simulado_id == sim.id)
                .order_by(SimuladoQuestao.ordem).yield_per(500)]
            yield ("" if primeiro_sim else ",") + json.dumps(
                item, ensure_ascii=False)
            primeiro_sim = False
        yield '],"sessoes_login": ['
        yield from _linhas_json(_q_user(AuthSession), lambda s: {
            "criada_em": _valor(s.created_at),
            "expira_em": _valor(s.expires_at)})
        yield '],"vinculos_aparelho": ['
        yield from _linhas_json(_q_user(LocalClaim), lambda c: {
            "local_id": c.local_id, "criado_em": _valor(c.created_at)})
        yield "]"
        # S-118 (M5): metadados MCP da conta (sem salt/hash).
        for nome, modelo in (("chaves_mcp", McpKey),
                             ("auditoria_mcp", McpAudit)):
            yield f',"{nome}": ['
            if _tabela_existe(db, modelo):
                yield from _linhas_json(_q_user(modelo))
            yield "]"
        # S-246: pedidos Spider-gerador da conta, com respostas.
        yield ',"pedidos_spider": ['
        primeiro_pedido = True
        for tarefa in _pedidos_spider(db, user.id):
            yield ("" if primeiro_pedido else ",") + json.dumps(
                _pedido_spider_out(db, tarefa), ensure_ascii=False)
            primeiro_pedido = False
        yield "]"
        yield ('}, "nao_incluido": ['
               '"senha e seu hash (nunca saem do servidor)", '
               '"tokens de sessão e de recuperação de senha", '
               '"acervo base compartilhado e dados de outras contas", '
               '"caches compartilhados sem dono (áudio/questões geradas)"]}')

    nome_arquivo = ("editalize-meus-dados-"
                    + datetime.utcnow().strftime("%Y%m%d") + ".json")
    return StreamingResponse(
        _fluxo(), media_type="application/json",
        headers={
            "Content-Disposition":
                f'attachment; filename="{nome_arquivo}"',
            "Cache-Control": "no-store",
        })


def _flag_legada(db: Session, coluna, linha_id):
    """S-714: flag legada em texto ("false") lia True no ORM.
    Pelo CAST p/ texto: True/False explicito, None = NULL
    legado, "lixo" = valor fora do vocabulario (nunca prova
    nada, padrao S-678)."""
    linha = (db.query(cast(coluna, String))
             .filter(User.id == linha_id).first())
    bruto = linha[0] if linha else None
    if bruto is None:
        return None
    if isinstance(bruto, str):
        texto = bruto.strip().lower()
        if texto in ("true", "1", "sim"):
            return True
        if texto in ("false", "0", "nao", "não"):
            return False
    return "lixo"


class ExcluirContaIn(BaseModel):
    # S-145: tetos generosos (confirmacao real e "EXCLUIR", email
    # idem schemas de auth S-132); sem eles texto gigante era
    # stripado/normalizado inteiro antes da comparacao. S-152: senha
    # com teto generoso de 10240 (10x o SENHA_MAX 1024), preservando
    # a recusa de conferir_senha no intermediario.
    confirmacao: str = Field(default="", max_length=32)
    senha: str = Field(default="", max_length=10240)  # senha atual
    email: str = Field(default="", max_length=320)


def _ip_real(request: Request) -> str:
    # Mesmo critério do login (P1.6): último item do X-Forwarded-For.
    # S-143: so a cauda importa (ultimo item, do proxy); cadeia
    # forjada gigante nao e dividida inteira nem vira chave gigante.
    xff = request.headers.get("x-forwarded-for", "")[-512:]
    partes = [p.strip() for p in xff.split(",") if p.strip()]
    if partes:
        return partes[-1][:60]
    return request.client.host if request.client else "?"


@router.post("/auth/minha-conta/excluir")
def excluir_minha_conta(data: ExcluirContaIn, request: Request,
                        user: User = Depends(_usuario_atual),
                        db: Session = Depends(get_db)):
    """Apaga a conta e só os dados dela. Irreversível."""
    if (data.confirmacao or "").strip() != "EXCLUIR":
        raise HTTPException(
            400, "Para excluir, digite EXCLUIR (em maiúsculas) "
                 "no campo de confirmação.")
    ip = _ip_real(request)
    if auth_svc.login_bloqueado(user.email, ip):
        raise HTTPException(
            429, "Muitas tentativas seguidas. Espere alguns minutos "
                 "e tente de novo.")
    senha = data.senha or ""
    if senha:
        # Senha informada precisa conferir — e-mail certo não salva
        # senha errada (senão a senha viraria enfeite).
        if not auth_svc.conferir_senha(senha, user.password_hash):
            auth_svc.registrar_falha(user.email, ip)
            raise HTTPException(401, "Senha incorreta. "
                                     "Nada foi excluído.")
    elif not (_flag_legada(db, User.email_verificado, user.id) is True
              and _flag_legada(db, User.senha_definida, user.id)
              in (False, None)
              and auth_svc.normalizar_email(data.email or "")
              == user.email):
        # Sem senha: só conta Google verificada SEM senha definida
        # (S-261: vinculada com senha conhecida exige a senha —
        # quem rouba a sessao sabe o e-mail), digitando o e-mail.
        # Legada NULL mantem o caminho antigo. S-714: flags pelo
        # CAST — "false" em texto nao verifica nem define senha,
        # e lixo nao prova nenhuma das duas.
        raise HTTPException(
            401, "Informe sua senha atual para excluir a conta. "
                 "Se você entra com o Google, digite o e-mail "
                 "da conta no campo indicado.")
    auth_svc.limpar_falhas(user.email, ip)

    # S-304: donos capturados ANTES de apagar o claim — apagar o
    # vinculo sem apagar o dado aluno:<id> tornava o aparelho
    # herdavel pela proxima conta que reivindicasse.
    donos = _donos(db, user)
    apagados: dict = {}
    caminhos_disco: list = []  # S-365: stored_path dos arquivos apagados
    try:
        # 1) Filhos de simulado e tabelas pessoais (donos da conta).
        ids_sim = [i for (i,) in db.query(Simulado.id)
                   .filter(Simulado.owner_id.in_(donos)).all()]
        apagados["simulado_questoes"] = (
            db.query(SimuladoQuestao)
            .filter(SimuladoQuestao.simulado_id.in_(ids_sim or [0]))
            .delete(synchronize_session=False))
        apagados["simulados"] = (
            db.query(Simulado).filter(Simulado.owner_id.in_(donos))
            .delete(synchronize_session=False))
        for nome, modelo in _TABELAS_DONO:
            if modelo in (Question, SourceFile):
                continue  # tratados abaixo, com a trava de referência
            apagados[nome] = (
                db.query(modelo).filter(modelo.owner_id.in_(donos))
                .delete(synchronize_session=False))

        # 2) Questões pessoais: apaga as que ninguém mais referencia.
        #    Referenciada por outra pessoa = desvincula, não apaga
        #    dado alheio junto.
        ids_q = [i for (i,) in db.query(Question.id)
                 .filter(Question.owner_id.in_(donos)).all()]
        referenciadas = set()
        if ids_q:
            for modelo_ref in (Attempt, RevisaoEspacada,
                               SimuladoQuestao):
                referenciadas |= {
                    qid for (qid,) in db.query(modelo_ref.question_id)
                    .filter(modelo_ref.question_id.in_(ids_q)).all()}
            # S-304: card de erro (ref fraca) e destaque (scope
            # q:<id>:) de outra conta tambem referenciam — sem
            # eles a questao era apagada e os dois ficavam orfaos
            # (padrao que o S-245 ja usa no apagar import).
            refs = {str(i) for i in ids_q}
            referenciadas |= {
                int(ref) for (ref,) in db.query(ItemRevisao.ref)
                .filter(ItemRevisao.tipo == "erro",
                        ItemRevisao.ref.in_(refs)).distinct().all()
                if ref.isdigit()}
            # S-422: scope q:001:enunciado (zero a esquerda, aceito
            # no sync) e q:1 (sem sufixo) referenciam a questao;
            # o LIKE q:<id>:% cru nao reconhecia e a questao era
            # apagada deixando o destaque alheio orfao.
            ids_set = set(ids_q)
            for (scope,) in (db.query(DestaqueTexto.scope)
                             .filter(DestaqueTexto.scope.like("q:%"))
                             .distinct().all()):
                partes = (scope or "").split(":")
                if len(partes) >= 2 and partes[1].isascii() \
                        and partes[1].isdigit() \
                        and int(partes[1]) in ids_set:
                    referenciadas.add(int(partes[1]))
            # As referências da própria conta já foram apagadas no
            # passo 1; o que restou é de outra pessoa.
        desvinculadas = 0
        if referenciadas:
            desvinculadas = (
                db.query(Question)
                .filter(Question.id.in_(referenciadas),
                        Question.owner_id.in_(donos))
                .update({Question.owner_id: OWNER_EXCLUIDO},
                        synchronize_session=False))
        apagados["questoes_pessoais"] = (
            db.query(Question).filter(Question.owner_id.in_(donos))
            .delete(synchronize_session=False))

        # 3) Arquivos importados: apaga os sem questão restante;
        #    referenciado por questão que ficou = desvincula e limpa
        #    nome/texto (podem ser documento pessoal).
        arquivos_conta = (db.query(SourceFile.id, SourceFile.stored_path)
                          .filter(SourceFile.owner_id.in_(donos)).all())
        ids_f = [i for (i, _p) in arquivos_conta]
        arquivos_presos = set()
        if ids_f:
            arquivos_presos = {
                fid for (fid,) in db.query(Question.source_file_id)
                .filter(Question.source_file_id.in_(ids_f)).all()
                if fid is not None}
        if arquivos_presos:
            db.query(SourceFile).filter(
                SourceFile.id.in_(arquivos_presos),
                SourceFile.owner_id.in_(donos)).update(
                {SourceFile.owner_id: OWNER_EXCLUIDO,
                 SourceFile.original_name: "arquivo removido",
                 SourceFile.extracted_text: ""},
                synchronize_session=False)
        apagados["arquivos_importados"] = (
            db.query(SourceFile).filter(SourceFile.owner_id.in_(donos))
            .delete(synchronize_session=False))
        # S-365: so os que sairam de verdade (preso/desvinculado fica);
        # o unlink e depois do commit, conferindo referencia restante.
        caminhos_disco = [p for (fid, p) in arquivos_conta
                          if fid not in arquivos_presos and p]

        # 4) Sessões, recuperação, vínculos e a conta em si.
        apagados["sessoes_login"] = (
            db.query(AuthSession)
            .filter(AuthSession.user_id == user.id)
            .delete(synchronize_session=False))
        apagados["tokens_recuperacao"] = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.user_id == user.id)
            .delete(synchronize_session=False))
        apagados["vinculos_aparelho"] = (
            db.query(LocalClaim)
            .filter(LocalClaim.user_id == user.id)
            .delete(synchronize_session=False))
        # S-118 (M5): chave/auditoria MCP da conta nao ficam orfas
        # (hash/prefixo/IP ligados ao user_id excluido).
        for nome, modelo in (("auditoria_mcp", McpAudit),
                             ("chaves_mcp", McpKey)):
            apagados[nome] = (
                db.query(modelo).filter(modelo.user_id == user.id)
                .delete(synchronize_session=False)
                if _tabela_existe(db, modelo) else 0)
        # S-246: pedido Spider-gerador da conta sai junto (respostas
        # primeiro); tarefa de outro sender/conta nao e tocada.
        from .agents import AgentResponse as _AgentResponse
        pedidos = _pedidos_spider(db, user.id)
        ids_pedidos = [t.id for t in pedidos]
        apagados["pedidos_spider_respostas"] = (
            db.query(_AgentResponse)
            .filter(_AgentResponse.task_id.in_(ids_pedidos or [0]))
            .delete(synchronize_session=False)
            if ids_pedidos and _tabela_existe(db, _AgentResponse)
            else 0)
        apagados["pedidos_spider"] = 0
        for tarefa in pedidos:
            db.delete(tarefa)
            apagados["pedidos_spider"] += 1
        db.delete(user)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            500, "Não consegui excluir agora. Nada foi apagado; "
                 "tente de novo em instantes.")
    # S-365: a linha saiu no commit, mas o arquivo pessoal seguia no
    # disco orfao. Remove so caminho sem nenhuma linha restante
    # (outra conta pode referenciar o mesmo stored_path, padrao do
    # delete_import); falha de disco nao desfaz a exclusao ja feita.
    removidos_disco = 0
    for caminho in dict.fromkeys(caminhos_disco):
        restante = (db.query(SourceFile.id)
                    .filter(SourceFile.stored_path == caminho).first())
        if restante is not None:
            continue
        try:
            Path(caminho).unlink(missing_ok=True)
            removidos_disco += 1
        except OSError:
            pass
    apagados["arquivos_disco_removidos"] = removidos_disco
    return {"ok": True, "apagados": apagados,
            "questoes_desvinculadas": desvinculadas,
            "message": "Conta e dados pessoais excluídos. O acervo "
                       "base e as outras contas não foram tocados."}
