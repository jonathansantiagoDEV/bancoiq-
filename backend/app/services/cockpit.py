"""Cockpit do tópico, score explicável, tela Hoje e busca global.

Tudo calculado de dados reais que já existem (tentativas, revisão
espaçada, destaques, mapas, lei seca): nenhum número inventado.
Tópico sem prática tem score None ("sem dados"), nunca um valor falso.

Score do tópico (0-100), composição sempre mostrada ao aluno:
- desempenho (0-60): taxa de acerto x confiança da amostra
  (tentativas/(tentativas+5)); 1 acerto em 1 questão não vira 60.
- prática (0-15): volume, satura em 20 tentativas no tópico.
- revisão (0-10): proporção de revisões concluídas entre as que
  entraram na fila; sem fila, 0 com explicação.
- recência (0-15): decaimento pelo tempo desde a última prática
  (<=1d:15, <=3d:12, <=7d:9, <=15d:5, <=30d:2, depois 0).
"""
import json
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, case, cast, func
from sqlalchemy.orm import Session, defer

from ..config import settings
from ..models import (Attempt, DestaqueTexto, ItemRevisao, LegalText,
                      MapaMental, NotaTopico, Question, RevisaoEspacada, User)
from . import banco as _banco, curadoria, lei_seca, revisao as revisao_svc

OWNER_ACERVO = "local-dev"

def _horas_dia_num(concurso: dict) -> float | None:
    """horasDia da conta como numero sao (0 < h <= 24) ou None.

    S-066: valor invalido/infinito gravado no concurso_json
    derrubava o Hoje (float sem try na semente da grade e
    Overflow no meta). Invalido vira "sem meta", nunca 500.
    """
    horas = _horas_dia_bruto(concurso)
    return horas if horas is not None and horas <= 24 else None


def _horas_dia_bruto(concurso: dict) -> float | None:
    """Primeiro horasDia positivo e finito da conta, ou None.

    S-391: "horasdia" tudo minusculo (cliente/legado) era ignorado
    e a meta zerava; idem texto com virgula decimal pt-BR ("2,5").
    Canonico valido vence o alias. Bool nao vale (S-217:
    horasDia=true virava meta de 1h inventada). Sem o teto de 24:
    quem grava (preferencias) capa em 24 como antes; quem le a
    meta (_horas_dia_num) recusa acima de 24 como antes.
    """
    for chave in ("horasDia", "horasdia"):
        bruto = (concurso or {}).get(chave)
        if isinstance(bruto, bool) or bruto is None:
            continue
        if isinstance(bruto, str):
            bruto = bruto.strip().replace(",", ".")
        try:
            horas = float(bruto or 0)
        except (TypeError, ValueError, OverflowError):
            # S-559: inteiro gigante legado (10**400 no JSON)
            # estoura o float() antes da guarda de finito; vale
            # ausente, com fallback p/ o alias como o lixo (S-391).
            continue
        if horas > 0 and horas not in (float("inf"), float("-inf")) \
                and horas == horas:
            return horas
    return None


def _usuario_conta(db, uid):
    """S-866: User com datas pelo CAST + defer (padrao S-817) --
    created_at/termos_aceitos_em legados ilegiveis estouravam
    no load cru e preset/concurso/materias respondiam 500.
    Data legivel vale a data (so na leitura, sem reescrever)."""
    linha = (db.query(User, cast(User.created_at, String),
                      cast(User.termos_aceitos_em, String))
             .options(defer(User.created_at),
                      defer(User.termos_aceitos_em))
             .filter(User.id == uid).first())
    if linha is None:
        return None
    u, criado, termos = linha
    u.__dict__["created_at"] = revisao_svc._data_legada(criado)
    u.__dict__["termos_aceitos_em"] = revisao_svc._data_legada(termos)
    return u


def conta_principal(db, dono) -> bool:
    """S-415: conta principal (dono do acervo/cronograma pessoal),
    identificada no servidor, sem depender de registro local.

    Mesma regra do admin: com ADMIN_EMAILS configurado, principal e
    quem tem conta com e-mail na lista; sem a variavel, a primeira
    conta (menor User.id), que e a do John, para a troca de
    configuracao nunca tranca-lo fora. Visitante/id invalido nunca.
    Aceita User, "user:<id>" ou id inteiro."""
    uid = email = None
    if isinstance(dono, User):
        uid, email = dono.id, dono.email
    elif isinstance(dono, int) and not isinstance(dono, bool):
        uid = dono
    elif isinstance(dono, str) and dono.startswith("user:"):
        try:
            uid = int(dono.split(":", 1)[1])
        except ValueError:
            return False
    else:
        return False
    if uid is None:
        return False
    bruto = getattr(settings, "admin_emails", "") or ""
    emails = {e.strip().lower()
              for e in bruto.replace(";", ",").replace(" ", ",").split(",")
              if e.strip()}
    if emails:
        if email is None:
            # S-866: so o e-mail pelo CAST -- db.get carregava o
            # User inteiro e data legada ilegivel derrubava.
            email = (db.query(cast(User.email, String))
                     .filter(User.id == uid).scalar())
        if isinstance(email, bytes):  # S-866: e-mail BLOB legivel
            email = email.decode("utf-8", "ignore")
        return bool(isinstance(email, str) and email.strip()
                    and email.strip().lower() in emails)
    primeiro = db.query(func.min(User.id)).scalar()
    return primeiro is not None and uid == primeiro


def preset_efetivo(db, dono: str, preset: str | None = None) -> str:
    """Preset da exibição: explícito do cliente ou salvo na conta.
    Qualquer concurso é o padrão: conta nova sem concurso é genérica.
    S-415: o auto-preset legado (conta pre-21/12 sem concurso salvo)
    vale so para a conta principal; outra conta antiga nao nasce
    com o cronograma pessoal do John. Preset ja salvo na conta
    continua preservado para qualquer dono."""
    # Preset pedido pelo cliente só vale para conta antiga que já o
    # tinha: conta nova não ganha matéria padrão nem por parâmetro.
    pedido = str(preset or "").strip().lower()
    if dono.startswith("user:"):
        try:
            uid = int(dono.split(":", 1)[1])
        except ValueError:
            return ""
        u = _usuario_conta(db, uid)  # S-866
        if u is None:
            return ""
        try:
            c = json.loads(getattr(u, "concurso_json", "") or "")
        except Exception:
            c = None
        if isinstance(c, dict) and isinstance(c.get("preset"), str) \
                and c["preset"].strip():
            # S-217: preset nao-texto virava o repr "['dpe-pb']"
            # como preset efetivo; so texto vale.
            salvo = c["preset"].strip().lower()
            return pedido if pedido == salvo else salvo
        if isinstance(c, dict) and c.get("nome"):
            return ""  # concurso próprio sem preset: genérico
        criado = _sem_tz(getattr(u, "created_at", None))
        if (criado is not None and criado < datetime(2026, 12, 21, 3, 0)
                and conta_principal(db, u)):
            return "dpe-pb"  # legado da principal: preserva
        return ""
    # Visitante (sem conta): preset só quando ele mesmo pede
    # explicitamente na tela; sem pedido, genérico — nada nasce
    # com matéria padrão. Conta nova logada segue bloqueada acima.
    return pedido if pedido == "dpe-pb" else ""


def _concurso_da_conta(db, dono: str) -> dict:
    if not dono.startswith("user:"):
        return {}
    try:
        uid = int(dono.split(":", 1)[1])
    except ValueError:
        return {}
    u = _usuario_conta(db, uid)  # S-866
    if u is None:
        return {}
    try:
        c = json.loads(getattr(u, "concurso_json", "") or "")
    except Exception:
        return {}
    return c if isinstance(c, dict) else {}


def _materias_da_conta(db, dono: str) -> list[str]:
    """Matérias cadastradas pela própria conta (vazio = sem cadastro)."""
    if not dono.startswith("user:"):
        return []
    try:
        uid = int(dono.split(":", 1)[1])
    except ValueError:
        return []
    u = _usuario_conta(db, uid)  # S-866
    if u is None:
        return []
    try:
        c = json.loads(getattr(u, "concurso_json", "") or "")
    except Exception:
        return []
    if not isinstance(c, dict):
        return []
    # S-167 (L16): dado legado fora do tipo — string e UMA materia,
    # nunca iterada caractere a caractere; item nao-texto e ignorado.
    materias = _nomes_materias(c.get("materias"))
    blocos = c.get("blocos")
    for bloco in blocos if isinstance(blocos, list) else []:
        if isinstance(bloco, dict):
            for nome in _nomes_materias(bloco.get("materias")):
                if nome not in materias:
                    materias.append(nome)
    return materias


def _nomes_materias(valor) -> list[str]:
    if isinstance(valor, str):
        nome = valor.strip()
        return [nome] if nome else []
    if not isinstance(valor, list):
        return []
    nomes = []
    for mat in valor:
        bruto = mat.get("nome") if isinstance(mat, dict) else mat
        if isinstance(bruto, str) and bruto.strip():
            nomes.append(bruto.strip())
    return nomes


def _fora_dpe(preset: str, disciplina: str | None) -> bool:
    return preset == "dpe-pb" and curadoria.fora_do_edital_dpe(disciplina)


# Edital DPE-PB Técnico sem especialidade: 3 matérias de Conhecimentos
# Gerais + 6 blocos de Conhecimentos Específicos = 9 matérias/blocos.
# Os grupos vulneráveis são UM bloco; os cinco nomes seguem como
# subtemas internos de classificação (tópicos/questões não mudam),
# só a apresentação/contagem por disciplina usa o bloco único.
BLOCO_VULNERAVEIS_DPE = "Direito da Criança, do Adolescente, do Idoso, da Pessoa com Deficiência, da Mulher e da Pessoa em Situação de Rua"
SUBTEMAS_VULNERAVEIS_DPE = {
    "Direito da Criança e do Adolescente", "Direito do Idoso",
    "Direito da Pessoa com Deficiência", "Direito da Mulher",
    "Direito da Pessoa em Situação de Rua",
}


def _disciplina_edital(preset: str, disciplina: str) -> str:
    if preset == "dpe-pb" and disciplina in SUBTEMAS_VULNERAVEIS_DPE:
        return BLOCO_VULNERAVEIS_DPE
    return disciplina


def _owners(db, dono):
    from . import banco as _banco
    return _banco.owners_visiveis(db, dono)
INTERVALOS = revisao_svc.INTERVALOS

# Disciplina do edital -> leis relacionadas: DERIVADO do catálogo da lei
# seca (fonte única). Lista fixa aqui já deixou lei nova de fora (9.784,
# DUDH, PIDCP, Convenção PcD entraram no catálogo e não apareciam no
# tópico). Lei nova no catálogo entra sozinha na disciplina dela.
_LEIS_EXTRAS = {  # cruzadas, fora do grupo da disciplina no catálogo
    "Direito Administrativo": ["cf88-b"],
    "Direitos Humanos": ["cf88-b"],
}
LEIS_POR_DISCIPLINA: dict[str, list[str]] = {}
for _grupo in lei_seca.CATALOG:
    _chaves = LEIS_POR_DISCIPLINA.setdefault(_grupo["subject"], [])
    for _lei in _grupo["topics"]:
        if _lei["key"] not in _chaves:
            _chaves.append(_lei["key"])
for _disc, _extras in _LEIS_EXTRAS.items():
    for _key in _extras:
        if _key not in LEIS_POR_DISCIPLINA.setdefault(_disc, []):
            LEIS_POR_DISCIPLINA[_disc].append(_key)

# Matéria principal do cronograma semanal aceito por John (seg=0).
CRONOGRAMA_SEMANA = {
    0: "Direito Administrativo",
    1: "Direito Constitucional",
    2: "Direitos Humanos",
    3: "Direito do Consumidor",
    4: "Direito da Criança e do Adolescente",
    5: "Direito da Pessoa com Deficiência",
    6: "Legislação da Defensoria",
}


def _agora(agora=None):
    return _sem_tz(agora) or datetime.utcnow()


def _sem_tz(valor):
    """Postgres pode devolver datetime com fuso; comparações com o
    relógio ingênuo do app (UTC) não podem quebrar a tela.
    S-167 (L16): converte para UTC antes de tirar o fuso — só remover
    deslocava o instante pelo offset (ex.: -03 virava 3h a menos)."""
    if valor is None:
        return None
    try:
        if valor.tzinfo:
            try:
                return valor.astimezone(timezone.utc).replace(tzinfo=None)
            except OverflowError:
                # S-568: aware no extremo do calendario estoura a
                # conversao p/ UTC; vale o limite (max/min).
                return (datetime.max if valor.utcoffset() < timedelta(0)
                        else datetime.min)
        return valor
    except AttributeError:
        return None


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "")
                   if not unicodedata.combining(c)).lower()


def _segundos_legado(valor) -> int:
    """S-523: elapsed_seconds legado fora de tipo (texto "NaN"/
    "abc", NaN/Infinity float) derrubava o Hoje na soma de minutos
    da semana (TypeError com texto, round(NaN) com float). Texto
    numerico vale como numero (padrao S-509/S-510); lixo vale 0,
    sem apagar a tentativa."""
    if isinstance(valor, bool):
        return 0
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        return int(valor) if valor == valor \
            and abs(valor) != float("inf") else 0
    if isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        if digitos.isascii() and digitos.isdigit() and len(digitos) <= 18:
            return int(texto)
    return 0


def _etapa_card(valor) -> int:
    """S-532: etapa do card (ItemRevisao) fora de tipo (texto
    "abc", fracionaria, NaN) derrubava _item_out/avanco com
    min/max crus — S-320 cobriu negativa, S-520 a fila. Mesma
    regra da fila (revisao._etapa): texto numerico vale como
    numero, lixo vale 0, clampada em 0..3."""
    return revisao_svc._etapa(valor)


def _concluido_card(db, item) -> bool:
    """S-679: concluido gravado "false" em texto lia True no ORM
    e o card nunca avancava; pelo CAST, so afirmativo explicito
    conclui (padrao S-595). Sem id, vale o atributo."""
    if item is None or item.id is None:
        return bool(item.concluido) if item is not None else False
    bruto = (db.query(cast(ItemRevisao.concluido, String))
             .filter(ItemRevisao.id == item.id).scalar())
    return revisao_svc._bool_legado(bruto) is True


def _card_ativo():
    # S-679: "true" em texto nao casa isnot(True) e card
    # concluido voltava p/ Hoje/detalhe; pelo CAST (S-641).
    return func.coalesce(
        func.lower(func.trim(cast(ItemRevisao.concluido, String))),
        "").notin_(("true", "1", "sim"))


def _flag_texto(coluna):
    return func.lower(func.trim(cast(coluna, String)))


def _flag_nao_afirmativa(coluna):
    # S-691/S-692: flag em texto ("true") nao casa isnot(True)
    # no SQL e curadoria/arquivada vazava p/ busca/indice/topicos;
    # pelo CAST, so afirmativa explicita exclui (padrao S-641).
    return func.coalesce(_flag_texto(coluna), "").notin_(
        ("true", "1", "sim"))


def _flag_afirmativa(coluna):
    return _flag_texto(coluna).in_(("true", "1", "sim"))


def _recencia(dias: float | None) -> int:
    if dias is None:
        return 0
    for limite, pontos in ((1, 15), (3, 12), (7, 9), (15, 5), (30, 2)):
        if dias <= limite:
            return pontos
    return 0


def _status(score):
    if score is None:
        return "sem_dados"
    if score < 40:
        return "critico"
    if score < 65:
        return "atencao"
    if score < 85:
        return "bom"
    return "forte"


def _dados_topicos(db: Session, dono: str, agora: datetime,
                   preset: str | None = None,
                   alvo: tuple[str, str] | None = None) -> dict:
    """Agrega por (disciplina, tópico): questões do acervo, tentativas do
    aluno, fila de revisão e última prática.

    S-012 (tópico trava >30s): com `alvo`, só o tópico pedido é agregado
    e tentativas/revisões são filtradas pelos ids dele no banco, em vez
    de carregar o histórico inteiro para abrir UM tópico. O enunciado
    entra só pelo prefixo: corrigir_disciplina só lê "Disciplina -
    Tópico -" (nome mais longo do edital 45 + separador 3 + tópico de
    até 90 + separador 3 + 1 char do texto = 142, senão o strip()
    come o espaço final do separador e o tópico de 90 cai no
    gravado; tópico >90 já cai no gravado), então 142 chars dão
    o mesmo resultado sem arrastar o texto inteiro.
    S-017 degrau 1: canônica/tópico/fora-do-edital cacheados por par
    (disciplina, tópico) corrigido na chamada (norm() por linha era o
    custo), tentativas agregadas no SQL por questão e revisão só com
    as colunas usadas, sem objeto ORM completo. Sem tocar em dado."""
    preset = preset_efetivo(db, dono, preset)
    owners = _owners(db, dono)
    # S-343: pessoal+base, a mesma questao conta uma vez (1a copia
    # por id, igual sessao/facetas); enunciado inteiro so nesse caso,
    # dono unico mantem o prefixo leve do S-012.
    multi = len(owners) > 1
    enunciado = Question.statement if multi else func.substr(
        func.ltrim(Question.statement, " \t\n\r"), 1, 142)
    questoes = (db.query(Question.id, Question.subject, Question.topic,
                         enunciado)
                .filter(Question.owner_id.in_(owners),
                        _flag_nao_afirmativa(Question.needs_review),
                        _flag_nao_afirmativa(Question.arquivada))
                .order_by(Question.id).all())
    topicos: dict[tuple[str, str], dict] = {}
    questao_topico: dict[int, tuple[str, str]] = {}
    canonico: dict[int, int] = {}
    _vistos_dup: dict[str, tuple[int, tuple[str, str]]] = {}
    _chave_cache: dict[tuple[str, str], tuple[str, str] | None] = {}
    for qid, disciplina, topico, enunciado in questoes:
        # disciplina efetiva (prefixo explícito manda), igual à tela de
        # Questões: sem isto Disciplinas contava 264 e Questões 293 em
        # Constitucional, porque parte do acervo tem subject de outra
        # matéria gravado (correção na leitura, banco intocado)
        # S-794: subject/topic/enunciado legados em BLOB chegavam
        # bytes e a questao caia em "A classificar" (padrao
        # S-744); texto legivel gravado vale como texto.
        enunciado = _texto_legado(enunciado)
        disciplina, topico = curadoria.corrigir_disciplina(
            _texto_legado(disciplina), _texto_legado(topico),
            enunciado)
        # disciplina/tópico canônicos: apelido antigo ("Português") e
        # "Não classificado"/tópico=disciplina não viram tópicos à parte
        disciplina = disciplina if isinstance(disciplina, str) else ""
        topico = topico if isinstance(topico, str) else ""
        chave = _chave_cache.get((disciplina, topico), False)
        if chave is False:
            # fora do edital DPE-PB: dado intacto, fora da tela (None)
            chave = None if _fora_dpe(preset, disciplina) else (
                curadoria.disciplina_canonica(disciplina),
                curadoria.topico_canonico(disciplina, topico))
            _chave_cache[(disciplina, topico)] = chave
        if chave is None:
            continue
        if multi:
            # S-367: dedupe ANTES do setdefault/alvo — copia com
            # disciplina/topico gravados divergentes criava topico
            # fantasma (0 questoes) e a tentativa nela contava no
            # topico errado. A copia aponta p/ a chave canonica (a
            # da 1a copia por id, S-343), nao p/ a chave dela.
            chave_dup = _banco.chave_enunciado(enunciado)
            if chave_dup and chave_dup in _vistos_dup:
                canon_id, canon_chave = _vistos_dup[chave_dup]
                canonico[qid] = canon_id
                if alvo is None or canon_chave == alvo:
                    questao_topico[qid] = canon_chave
                    topicos[canon_chave]["alias_ids"][qid] = canon_id
                continue
            if chave_dup:
                _vistos_dup[chave_dup] = (qid, chave)
        if alvo is not None and chave != alvo:
            continue
        questao_topico[qid] = chave
        t = topicos.setdefault(chave, {
            "disciplina": chave[0], "topico": chave[1], "questoes": 0,
            "question_ids": [], "alias_ids": {}, "tentativas": 0,
            "acertos": 0, "erros": 0,
            "ultima_pratica": None, "respondidas": set(),
            "revisao_ativas": 0, "revisao_vencidas": 0,
            "revisao_concluidas": 0, "proxima_revisao": None,
        })
        t["questoes"] += 1
        t["question_ids"].append(qid)
    # Agregado por questão no SQL: tentativas/acertos/última prática
    # sem carregar o histórico linha a linha (erros = total - acertos,
    # pois is_correct nulo fica fora, igual ao laço anterior).
    # S-692: is_correct pelo CAST -- " sim " e acerto, "false" e
    # erro e lixo fica fora do total (padrao S-604); o is_(True)
    # cru transformava acerto em texto em erro.
    q_tentativas = (db.query(
                        Attempt.question_id,
                        func.sum(case((_flag_texto(Attempt.is_correct).in_(
                            ("true", "1", "sim", "false", "0", "nao",
                             "não")), 1), else_=0)),
                        func.sum(case((_flag_afirmativa(
                            Attempt.is_correct), 1), else_=0)))
                    .filter(Attempt.owner_id == dono,
                            Attempt.is_correct.isnot(None))
                    .group_by(Attempt.question_id))
    if alvo is not None:
        q_tentativas = q_tentativas.filter(
            Attempt.question_id.in_(list(questao_topico)))
    for qid, total, acertos in q_tentativas.all():
        chave = questao_topico.get(qid)
        if not chave:
            continue
        t = topicos[chave]
        acertos = int(acertos or 0)
        t["tentativas"] += total
        t["acertos"] += acertos
        t["erros"] += total - acertos
        t["respondidas"].add(canonico.get(qid, qid))
    # S-818: ultima pratica pela data parseada (CAST, padrao
    # S-768) -- func.max(created_at) cru devolvia o maximo
    # ilegivel/BLOB e o processor DateTime derrubava
    # topicos/Hoje com 500 p/ sempre. Sem data provavel a
    # tentativa conta no total, mas nao vira ultima pratica;
    # data legivel em texto/BLOB vale a data.
    q_datas = (db.query(Attempt.question_id,
                        cast(Attempt.created_at, String))
               .filter(Attempt.owner_id == dono,
                       Attempt.is_correct.isnot(None)))
    if alvo is not None:
        q_datas = q_datas.filter(
            Attempt.question_id.in_(list(questao_topico)))
    for qid, criada_em in q_datas.all():
        chave = questao_topico.get(qid)
        if not chave:
            continue
        quando = revisao_svc._data_legada(criada_em)
        t = topicos[chave]
        if quando and (t["ultima_pratica"] is None
                       or quando > t["ultima_pratica"]):
            t["ultima_pratica"] = quando
    # S-378: ordem deterministica p/ o dedupe abaixo — copia ativa
    # (nao concluida, NULL legado conta ativa) sempre vence a
    # concluida, e entre ativas fica a de vencimento mais antigo.
    # Sem order_by, quem entrava primeiro no banco decidia se o
    # topico tinha revisao vencida ou concluida (divergindo da
    # fila, que conta a copia ativa).
    q_revisao = (db.query(RevisaoEspacada.question_id,
                          # S-806: vencimento pelo CAST (padrao
                          # S-768) -- texto ilegivel/BLOB cru
                          # estourava no processor DateTime e
                          # topicos/Hoje respondiam 500 p/ sempre.
                          cast(RevisaoEspacada.vencimento, String),
                          cast(RevisaoEspacada.concluida, String))
                 .filter(RevisaoEspacada.owner_id == dono)
                 # S-692: concluida pelo CAST (padrao S-595)
                 .order_by(case((_flag_afirmativa(
                                RevisaoEspacada.concluida), 1),
                                else_=0),
                           # S-387: NULL por ultimo nos dois bancos
                           # (SQLite poe primeiro, Postgres por
                           # ultimo): copia ativa sem data nao
                           # esconde a ativa vencida no dedupe.
                           case((RevisaoEspacada.vencimento.is_(None), 1),
                                else_=0),
                           RevisaoEspacada.vencimento.asc(),
                           RevisaoEspacada.question_id.asc()))
    if alvo is not None:
        q_revisao = q_revisao.filter(
            RevisaoEspacada.question_id.in_(list(questao_topico)))
    _revisao_contada: set[int] = set()
    for qid, vencimento, concluida in q_revisao.all():
        chave = questao_topico.get(qid)
        if not chave:
            continue
        # S-343: card nas duas copias = uma revisao so
        if canonico.get(qid, qid) in _revisao_contada:
            continue
        _revisao_contada.add(canonico.get(qid, qid))
        t = topicos[chave]
        # S-806: data parseavel em texto/BLOB vale a data; resto
        # vale None (sem vencimento provavel), igual a fila.
        vencimento = revisao_svc._data_legada(vencimento)
        if revisao_svc._bool_legado(concluida) is True:  # S-692
            t["revisao_concluidas"] += 1
        else:
            t["revisao_ativas"] += 1
            if vencimento and vencimento <= agora:
                t["revisao_vencidas"] += 1
            # S-011: proxima e a FUTURA mais perto, igual a fila de
            # revisao; vencida ja conta em revisao_vencidas e nao vira
            # "proxima revisao" com data passada no detalhe do topico.
            if vencimento and vencimento > agora and (
                    t["proxima_revisao"] is None
                    or vencimento < t["proxima_revisao"]):
                t["proxima_revisao"] = vencimento
    return topicos


def _score(t: dict, agora: datetime) -> dict:
    tentativas = t["tentativas"]
    if tentativas == 0:
        return {"score": None, "status": "sem_dados", "componentes": [],
                "motivo": "Sem prática ainda neste tópico: a pontuação nasce "
                          "das suas respostas, não de chute."}
    taxa = t["acertos"] / tentativas
    confianca = tentativas / (tentativas + 5)
    desempenho = round(60 * taxa * confianca)
    pratica = round(15 * min(tentativas, 20) / 20)
    total_fila = t["revisao_ativas"] + t["revisao_concluidas"]
    revisao = round(10 * t["revisao_concluidas"] / total_fila) if total_fila else 0
    dias = ((agora - t["ultima_pratica"]).total_seconds() / 86400
            if t["ultima_pratica"] else None)
    recencia = _recencia(dias)
    score = max(0, min(100, desempenho + pratica + revisao + recencia))
    componentes = [
        {"nome": "Desempenho", "pontos": desempenho, "maximo": 60,
         "explicacao": f"{t['acertos']}/{tentativas} acertos "
                       f"({round(taxa * 100)}%), ajustado pelo tamanho da amostra."},
        {"nome": "Prática", "pontos": pratica, "maximo": 15,
         "explicacao": f"{tentativas} tentativas no tópico; satura em 20."},
        {"nome": "Revisão", "pontos": revisao, "maximo": 10,
         "explicacao": (f"{t['revisao_concluidas']} de {total_fila} revisões concluídas."
                        if total_fila else
                        "Nenhuma questão deste tópico entrou na fila de revisão ainda.")},
        {"nome": "Recência", "pontos": recencia, "maximo": 15,
         "explicacao": (f"Última prática há {max(0, int(dias))} dias; "
                        "a pontuação cai com o tempo sem revisar."
                        if dias is not None else "Sem prática registrada.")},
    ]
    if t["revisao_vencidas"]:
        motivo = (f"{t['revisao_vencidas']} revisões vencidas neste tópico: "
                  "revisar hoje rende mais que questão nova.")
    elif taxa < 0.6 and tentativas >= 5:
        motivo = (f"Acerto de {round(taxa * 100)}% em {tentativas} tentativas: "
                  "tópico fraco, volta para a lei seca e refaz questões.")
    elif dias is not None and dias > 7:
        motivo = f"Sem prática há {int(dias)} dias: a pontuação está caindo."
    elif tentativas < 5:
        motivo = "Poucos dados ainda: mais questões deixam a pontuação confiável."
    else:
        motivo = "Tópico em dia: mantenha com revisão espaçada."
    # Amostra pequena não é "crítico": 1/1 acerto com score baixo por
    # falta de prática vira "poucos dados", nunca alarme vermelho.
    status = "poucos_dados" if tentativas < 5 else _status(score)
    return {"score": score, "status": status,
            "componentes": componentes, "motivo": motivo}


def _topico_out(t: dict, agora: datetime) -> dict:
    s = _score(t, agora)
    return {
        "disciplina": t["disciplina"], "topico": t["topico"],
        "a_classificar": t["topico"] == curadoria.A_CLASSIFICAR
                         or t["disciplina"] == curadoria.A_CLASSIFICAR,
        "questoes": t["questoes"], "tentativas": t["tentativas"],
        "acertos": t["acertos"], "erros": t["erros"],
        "taxa_acerto": round(t["acertos"] / t["tentativas"] * 100)
                       if t["tentativas"] else None,
        "respondidas": len(t["respondidas"]),
        "ultima_pratica": t["ultima_pratica"].isoformat() + "Z"
                          if t["ultima_pratica"] else None,
        "revisao_ativas": t["revisao_ativas"],
        "revisao_vencidas": t["revisao_vencidas"],
        "revisao_concluidas": t["revisao_concluidas"],
        "proxima_revisao": t["proxima_revisao"].isoformat() + "Z"
                           if t["proxima_revisao"] else None,
        **s,
    }


def listar_topicos(db: Session, dono: str, agora=None, preset: str | None = None) -> dict:
    agora = _agora(agora)
    preset = preset_efetivo(db, dono, preset)
    topicos = _dados_topicos(db, dono, agora, preset)
    lista = [_topico_out(t, agora) for t in topicos.values()]
    # fracos primeiro; sem dados por último; desempate por mais questões
    lista.sort(key=lambda x: (x["score"] is None,
                              x["score"] if x["score"] is not None else 0,
                              -x["questoes"], x["disciplina"], x["topico"]))
    disciplinas = []
    for disciplina in sorted({_disciplina_edital(preset, x["disciplina"]) for x in lista}):
        itens = [x for x in lista if _disciplina_edital(preset, x["disciplina"]) == disciplina]
        com_score = [x["score"] for x in itens if x["score"] is not None]
        classificados = [x for x in itens if not x["a_classificar"]]
        disciplinas.append({
            "disciplina": disciplina,
            # "topicos" = tópicos de verdade; o balde "A classificar"
            # vai separado para o total bater em qualquer tela
            "topicos": len(classificados),
            "topicos_total": len(itens),
            "questoes": sum(x["questoes"] for x in itens),
            "questoes_sem_topico": sum(x["questoes"] for x in itens
                                       if x["a_classificar"]),
            "tentativas": sum(x["tentativas"] for x in itens),
            "acertos": sum(x["acertos"] for x in itens),
            "erros": sum(x["erros"] for x in itens),
            "respondidas": sum(x["respondidas"] for x in itens),
            # tópico "concluído" = score bom (>=65); sem prática não conta
            "topicos_concluidos": sum(1 for x in classificados
                                      if x["score"] is not None and x["score"] >= 65),
            # praticado só conta tópico classificado (a classificar fora)
            "topicos_com_pratica": sum(1 for x in classificados
                                       if x["tentativas"] > 0),
            "score_medio": round(sum(com_score) / len(com_score)) if com_score else None,
            "revisao_vencidas": sum(x["revisao_vencidas"] for x in itens),
        })
    resumo = {
        "total_questoes": sum(x["questoes"] for x in lista),
        "total_topicos": sum(1 for x in lista if not x["a_classificar"]),
        "total_topicos_praticados": sum(1 for x in lista
                                        if not x["a_classificar"]
                                        and x["tentativas"] > 0),
        "total_topicos_com_a_classificar": len(lista),
        "questoes_sem_topico": sum(x["questoes"] for x in lista
                                   if x["a_classificar"]),
        "disciplinas": len(disciplinas),
    }
    return {"topicos": lista, "disciplinas": disciplinas, "resumo": resumo}


# Apelidos p/ lei do tópico vir primeiro mesmo sem número no nome.
_APELIDOS_LEI = {
    "l9784": ("processo administrativo",), "l8429": ("improbidade",),
    "l14133": ("licitac", "contratos administrativos"),
    "mdp": ("maria da penha",), "eca": (" eca", "(eca", "crianca e do adolescente"),
    "sinase": ("sinase",), "cdc": ("consumidor", "cdc"),
    "lgpd": ("lgpd", "protecao de dados"), "lai": ("acesso a informacao", " lai"),
    "l13460": ("usuario do servico publico", "ouvidoria"),
    "epd": ("lbi", "estatuto da pessoa com deficiencia", "inclusao"),
    "idoso": ("estatuto da pessoa idosa", "estatuto do idoso"),
    "pni": ("politica nacional do idoso",),
    "d7053": ("situacao de rua",), "l12845": ("violencia sexual",),
    "d678": ("pacto de sao jose", "convencao americana"),
    "dudh": ("declaracao universal",), "d592": ("pidcp", "direitos civis e politicos"),
    "d6949": ("convencao sobre os direitos das pessoas com deficiencia",),
    "lc80-1994": ("lei organica nacional da defensoria", "lc 80"),
    "cf88": ("constituicao federal",), "cf88-b": ("constituicao federal",),
}


def _leis_da_disciplina(disciplina: str, topico: str = "") -> list[dict]:
    # disciplina casa sem acento/caixa ("aplicada" x "Aplicada")
    alvo = _sem_acento(disciplina)
    chaves: list[str] = []
    for disc, keys in LEIS_POR_DISCIPLINA.items():
        if _sem_acento(disc) == alvo:
            chaves = list(keys)
            break
    # Lei citada no nome do tópico ("Processo administrativo (Lei
    # 9.784/1999)") vem primeiro — e entra mesmo se for de outro grupo
    # do catálogo: tópico nunca fica sem a própria lei.
    texto = _sem_acento(topico)
    numeros = {n.replace(".", "") for n in
               re.findall(r"\d{1,3}(?:\.\d{3})+(?:/\d{2,4})?|\d{3,5}/\d{2,4}", topico or "")}
    numeros = {n.split("/")[0] for n in numeros}
    citadas = []
    for grupo in lei_seca.CATALOG:
        for entrada in grupo["topics"]:
            titulo = _sem_acento(entrada["title"])
            nums_titulo = {n.replace(".", "").split("/")[0] for n in
                           re.findall(r"\d{1,3}(?:\.\d{3})+(?:/\d{2,4})?|\d{3,5}/\d{2,4}",
                                      entrada["title"])}
            apelidos = _APELIDOS_LEI.get(entrada["key"], ())
            if (numeros & nums_titulo) or any(a in texto for a in apelidos) or (
                    len(texto) >= 12 and texto in titulo):
                if entrada["key"] not in citadas:
                    citadas.append(entrada["key"])
    ordenadas = citadas + [k for k in chaves if k not in citadas]
    leis = []
    for key in ordenadas:
        entrada = lei_seca.find_entry(key)
        if entrada:
            leis.append({"key": key, "titulo": entrada["title"]})
    return leis


def detalhe_topico(db: Session, dono: str, disciplina: str, topico: str,
                   agora=None, preset: str | None = None) -> dict | None:
    agora = _agora(agora)
    disciplina = curadoria.disciplina_canonica(disciplina)
    if _fora_dpe(preset_efetivo(db, dono, preset), disciplina):
        return None
    topico = curadoria.topico_canonico(disciplina, topico)
    topicos = _dados_topicos(db, dono, agora, preset,
                             alvo=(disciplina, topico))
    t = topicos.get((disciplina, topico))
    if t is None:
        return None
    ids = t["question_ids"]
    # S-367: tentativa/destaque na copia duplicada (pessoal+base) vale
    # p/ a questao canonica — sem o alias o erro na copia sumia do
    # detalhe e a canonica aparecia como nova na sessao sugerida.
    alias = t.get("alias_ids") or {}
    todos_ids = ids + list(alias)
    # sessão sugerida: erros primeiro, depois não respondidas, depois o resto
    # S-315: ultima tentativa pela DATA da resposta, nao pela ordem de
    # chegada (id) — erro antigo sincronizado tarde ressuscitava erro
    # ja superado. Mesmo criterio de revisao.garantir_fila (S-247):
    # maximo por (created_at, id), created_at None vale minimo.
    ultima: dict[int, bool] = {}
    _chave_ultima: dict[int, tuple] = {}
    for qid, ok, quando, attempt_id in (
            # S-702: is_correct pelo CAST -- "false" lia True no
            # ORM e o erro sumia do detalhe; lixo nao prova nada
            # (questao segue nova), padrao S-692.
            db.query(Attempt.question_id,
                     cast(Attempt.is_correct, String),
                     # S-830: created_at pelo CAST (padrao S-768) --
                     # cru, o ilegivel/BLOB estourava no processor
                     # DateTime e o detalhe respondia 500.
                     cast(Attempt.created_at, String), Attempt.id)
            .filter(Attempt.owner_id == dono,
                    Attempt.question_id.in_(todos_ids),
                    Attempt.is_correct.isnot(None)).all()):
        ok = revisao_svc._bool_legado(ok)
        if ok is None:
            continue
        qid = alias.get(qid, qid)
        # S-830: sem data provavel vale minimo (nao prova ser a
        # ultima); data legivel em texto/BLOB vale a data.
        chave = (revisao_svc._data_legada(quando) or datetime.min,
                 attempt_id or 0)
        if qid not in _chave_ultima or chave > _chave_ultima[qid]:
            _chave_ultima[qid] = chave
            ultima[qid] = ok
    erros_ids = [i for i in ids if ultima.get(i) is False]
    novas_ids = [i for i in ids if i not in ultima]
    resto = [i for i in ids if ultima.get(i) is True]
    sessao_ids = (erros_ids + novas_ids + resto)[:20]
    # S-315: recente e pela data da resposta (created_at None = minimo,
    # vai para o fim), desempate pelo id — nao pela chegada do sync.
    # S-830: so colunas + created_at pelo CAST -- Attempt/Question
    # inteiros estouravam no processor DateTime com data legada
    # ilegivel, e no SQL o texto ilegivel ordenava como o mais
    # recente. Ordena pela data parseada, sem data por ultimo.
    _erros = []
    for attempt_id, qid_erro, criada_em, enunciado, base_legal in (
            db.query(Attempt.id, Question.id,
                     cast(Attempt.created_at, String),
                     Question.statement, Question.legal_basis)
            .join(Question, Question.id == Attempt.question_id)
            .filter(Attempt.owner_id == dono,
                    # S-702: negativo explicito pelo CAST; is_(False)
                    # cru nao casava "false" em texto.
                    _flag_texto(Attempt.is_correct).in_(
                        ("false", "0", "nao", "não")),
                    Question.id.in_(todos_ids)).all()):
        _erros.append((revisao_svc._data_legada(criada_em),
                       attempt_id or 0, qid_erro, enunciado, base_legal))
    _erros.sort(key=lambda e: (e[0] or datetime.min, e[1]),
                reverse=True)
    erros_recentes = [{
        "question_id": alias.get(qid_erro, qid_erro),
        # S-570: apoio nao-texto vale vazio, sem derrubar detalhe
        "statement": _texto_legado(enunciado)[:280],
        "quando": quando.isoformat() + "Z" if quando else None,
        "legal_basis": _texto_legado(base_legal),
    } for quando, _aid, qid_erro, enunciado, base_legal in _erros[:10]]
    # anotações: destaques da disciplina ou das questões do tópico
    anotacoes, grupos_vistos = [], set()
    # S-830: datas legadas ilegiveis fora do load (defer) em
    # destaque/mapa/nota/item -- a linha inteira estourava no
    # processor DateTime; a data exibida vem pelo CAST parseado.
    linhas = (db.query(DestaqueTexto)
              .options(defer(DestaqueTexto.atualizado_em),
                       defer(DestaqueTexto.criado_em))
              .filter(DestaqueTexto.owner_id == dono)
              .order_by(DestaqueTexto.atualizado_em.desc()).limit(2000).all())
    ids_set = set(todos_ids)
    for d in linhas:
        # S-570: scope/rotulo nao-texto nao derruba nem casa
        m = re.match(r"^q:(\d+):", _texto_legado(d.scope))
        do_topico = (_texto_legado(d.rotulo) == disciplina) \
            or (m and int(m.group(1)) in ids_set)
        if not do_topico:
            continue
        grupo = _texto_legado(d.grupo) or _texto_legado(d.client_id)
        if grupo in grupos_vistos:
            continue
        grupos_vistos.add(grupo)
        anotacoes.append(_anotacao_out(d, 400))
        if len(anotacoes) >= 50:
            break
    mapas = [_mapa_out(m)  # S-570
             for m in db.query(MapaMental)
             .options(defer(MapaMental.criado_em))  # S-830
             .filter(MapaMental.owner_id == dono,
                     MapaMental.disciplina == disciplina)
             .order_by(MapaMental.id.desc()).limit(20).all()]
    linha_nota = (db.query(NotaTopico,
                           cast(NotaTopico.atualizado_em, String))
                  .options(defer(NotaTopico.atualizado_em),  # S-830
                           defer(NotaTopico.criado_em))
                  .filter_by(owner_id=dono, disciplina=disciplina,
                             topico=topico).first())
    nota, nota_atualizada = linha_nota if linha_nota else (None, None)
    nota_atualizada = revisao_svc._data_legada(nota_atualizada)
    itens = []
    for item, vencimento_bruto in (
            db.query(ItemRevisao, cast(ItemRevisao.vencimento, String))
            .options(defer(ItemRevisao.vencimento),  # S-830
                     defer(ItemRevisao.criado_em),
                     defer(ItemRevisao.atualizado_em))
            .filter(ItemRevisao.owner_id == dono,
                    ItemRevisao.disciplina == disciplina,
                    ItemRevisao.topico == topico,
                    _card_ativo())  # S-679
            .order_by(case((ItemRevisao.vencimento.is_(None), 1),
                           else_=0),
                      ItemRevisao.vencimento.asc()).limit(50).all()):
        # Data parseada so na leitura (__dict__, sem dirty): o
        # gravado legado nao e apagado nem reescrito.
        item.__dict__["vencimento"] = revisao_svc._data_legada(
            vencimento_bruto)
        itens.append(_item_out(item))
    return {
        **_topico_out(t, agora),
        "sessao_ids": sessao_ids,
        "erros_ids": erros_ids[:20],
        "leis": (_leis_da_disciplina(disciplina, topico) if _banco.acervo_visivel(db, dono) else []),
        "anotacoes": anotacoes,
        "mapas": mapas,
        "erros_recentes": erros_recentes,
        "nota": _texto_legado(nota.texto) if nota else "",  # S-570
        "nota_atualizada_em": nota_atualizada.isoformat() + "Z"
                              if nota_atualizada else None,  # S-830
        "itens_revisao": itens,
    }


def salvar_nota(db: Session, dono: str, disciplina: str, topico: str,
                texto: str, agora=None, autorizar_nova=None) -> dict:
    agora = _agora(agora)
    # S-400: gravar na mesma forma canonica que detalhe_topico busca;
    # rotulo cru (apelido/caixa/espaco) criava nota orfa que nunca
    # aparecia no detalhe, uma por grafia.
    disciplina_c = curadoria.disciplina_canonica(disciplina)
    topico_c = curadoria.topico_canonico(disciplina_c, topico)
    # S-854: datas fora do load (defer, padrao S-830 na leitura)
    # -- nota legada com criado/atualizado ilegivel carregava
    # inteira e salvar respondia 500 para sempre.
    nota = (db.query(NotaTopico)
            .options(defer(NotaTopico.atualizado_em),
                     defer(NotaTopico.criado_em))
            .filter_by(owner_id=dono, disciplina=disciplina_c,
                       topico=topico_c)
            .first())
    if nota is None:
        # Nota legada gravada no apelido e a mesma nota: reaproveita
        # a linha (sem apagar nem duplicar) e ela passa a canonica.
        for legada in (db.query(NotaTopico)
                       .options(defer(NotaTopico.atualizado_em),
                                defer(NotaTopico.criado_em))
                       .filter_by(owner_id=dono).all()):
            # S-570: nota legada nao-texto nao derruba salvar outra
            if (curadoria.disciplina_canonica(
                    _texto_legado(legada.disciplina)) == disciplina_c
                    and curadoria.topico_canonico(
                        disciplina_c,
                        _texto_legado(legada.topico)) == topico_c):
                nota = legada
                break
    if nota is None:
        # S-028: cota so quando a linha vai nascer; atualizar nota
        # existente nao chama isto, nao queima cota.
        if autorizar_nova is not None:
            autorizar_nova()
        nota = NotaTopico(owner_id=dono, disciplina=disciplina_c,
                          topico=topico_c)
        db.add(nota)
    else:
        nota.disciplina = disciplina_c
        nota.topico = topico_c
    nota.texto = (texto or "")[:20000]
    nota.atualizado_em = agora
    db.commit()
    return {"ok": True, "atualizada_em": agora.isoformat() + "Z"}


# ------------------------------------------------ ciclo erro/grifo -> revisão
def _texto_legado(valor) -> str:
    """S-547: texto gravado como esta; nao-texto vale vazio, nunca
    derruba Hoje/detalhe no JSON (classe S-510). S-794: BLOB com
    texto legivel decodifica (padrao S-744), nao vira vazio."""
    if isinstance(valor, bytes):
        return valor.decode("utf-8", "ignore")
    return valor if isinstance(valor, str) else ""


def _anotacao_out(d, limite_texto: int, limite_nota: int | None = None) -> dict:
    """S-570: anotacao legada fora de tipo degrada so o campo;
    grupo cai para o client_id legivel, como antes."""
    nota = _texto_legado(d.nota)
    return {
        "client_id": _texto_legado(d.client_id),
        "grupo": _texto_legado(d.grupo) or _texto_legado(d.client_id),
        "scope": _texto_legado(d.scope), "cor": _texto_legado(d.cor),
        "tipo": _texto_legado(getattr(d, "tipo", None)) or "destaque",
        "texto": _texto_legado(d.texto)[:limite_texto],
        "nota": nota[:limite_nota] if limite_nota else nota,
        "rotulo": _texto_legado(d.rotulo),
    }


def _mapa_out(m) -> dict:
    """S-570: mapa legado fora de tipo degrada so o campo; titulo
    ilegivel cai para o nome original legivel, como antes."""
    return {"id": m.id,
            "titulo": _texto_legado(m.titulo)
            or _texto_legado(m.nome_original),
            "disciplina": _texto_legado(m.disciplina)}


def _item_out(i: ItemRevisao) -> dict:
    return {"id": i.id, "tipo": _texto_legado(i.tipo),
            "ref": _texto_legado(i.ref),
            "titulo": _texto_legado(i.titulo),
            "disciplina": _texto_legado(i.disciplina),
            "topico": _texto_legado(i.topico),
            # S-320/S-532: etapa legada negativa/fora de tipo nao
            # indexa do fim nem derruba a leitura do card
            "etapa": _etapa_card(i.etapa),
            "intervalo_dias": INTERVALOS[_etapa_card(i.etapa)],
            "vencimento": _sem_tz(i.vencimento).isoformat() + "Z"
                          if i.vencimento else None,
            # S-679: bruto do CAST quando veio; bool cru lia "false" True
            "concluido": revisao_svc._bool_legado(
                getattr(i, "_concluido_bruto", i.concluido)) is True}


def _buscar_item(db: Session, **filtros) -> ItemRevisao | None:
    """S-843: card pelo CAST + defer das datas (padrao S-830 no
    detalhe) -- vencimento/criado/atualizado legados ilegiveis
    estouravam no processor DateTime e registrar_erro (sync
    offline), registrar_acerto, criar_item_grifo e
    concluir_item respondiam 500 para sempre. Vencimento
    legivel vale a data; ilegivel vale None (sem data
    provavel, nao bloqueia o avanco)."""
    linha = (db.query(ItemRevisao,
                      cast(ItemRevisao.vencimento, String))
             .options(defer(ItemRevisao.vencimento),
                      defer(ItemRevisao.criado_em),
                      defer(ItemRevisao.atualizado_em))
             .filter_by(**filtros).first())
    if linha is None:
        return None
    item, vencimento = linha
    item.__dict__["vencimento"] = revisao_svc._data_legada(vencimento)
    return item


def _restaurar_datas_item(item: ItemRevisao, vencimento,
                          atualizado_em) -> None:
    """S-843: apos commit, expire recarregaria criado_em legado
    ilegivel ao ler qualquer campo do card; restaura as datas
    como committed (sem dirty, sem reescrever o gravado)."""
    from sqlalchemy.orm.attributes import set_committed_value
    set_committed_value(item, "vencimento", vencimento)
    set_committed_value(item, "atualizado_em", atualizado_em)
    if "criado_em" not in item.__dict__:
        set_committed_value(item, "criado_em", None)


def registrar_erro(db: Session, dono: str, questao: Question, agora=None) -> None:
    """Erro vira card de revisão do tópico (sem duplicar). Não commita."""
    agora = _agora(agora)
    ref = str(questao.id)
    item = _buscar_item(db, owner_id=dono, tipo="erro", ref=ref)  # S-843
    if item is None:
        item = ItemRevisao(owner_id=dono, tipo="erro", ref=ref,
                           criado_em=agora)
        db.add(item)
    # S-547: questao nao-texto vale vazia, sem derrubar o registro
    item.titulo = _texto_legado(questao.statement)[:400]
    # S-319: disciplina efetiva do prefixo explicito (classe S-309);
    # pelo subject cru, Previdenciario virava card de Constitucional.
    _disc, _top = curadoria.corrigir_disciplina(
        _texto_legado(questao.subject), _texto_legado(questao.topic),
        _texto_legado(questao.statement))
    _disc = _disc if isinstance(_disc, str) else ""
    _top = _top if isinstance(_top, str) else ""
    item.disciplina = curadoria.disciplina_canonica(_disc)
    item.topico = curadoria.topico_canonico(_disc, _top)
    item.etapa = 0
    item.vencimento = agora + timedelta(days=INTERVALOS[0])
    item.concluido = False
    item.atualizado_em = agora


def registrar_acerto(db: Session, dono: str, question_id: int, agora=None) -> None:
    """Acerto vencido avança o card de erro; no último intervalo conclui.
    Acerto antes de vencer não pula o espaçamento. Não commita."""
    agora = _agora(agora)
    item = _buscar_item(db, owner_id=dono, tipo="erro",
                        ref=str(question_id))  # S-843
    # S-387: vencimento aware (timestamptz) ou NULL legado nao
    # quebra; NULL = sem data, nao bloqueia (igual concluir_item).
    vencimento = _sem_tz(item.vencimento) if item is not None else None
    if item is None or _concluido_card(db, item) or (vencimento
                                          and vencimento > agora):
        return
    item.atualizado_em = agora
    # S-320/S-532: base clampada — etapa negativa/fora de tipo
    # avancava p/ INTERVALOS[-1] ou derrubava o avanco
    item.etapa = _etapa_card(item.etapa)
    if item.etapa >= len(INTERVALOS) - 1:
        item.concluido = True
    else:
        item.etapa += 1
        item.concluido = False  # S-679: normaliza o texto legado
        item.vencimento = agora + timedelta(days=INTERVALOS[item.etapa])


def criar_item_grifo(db: Session, dono: str, ref: str, titulo: str,
                     disciplina: str = "", topico: str = "", agora=None,
                     autorizar_nova=None) -> dict:
    agora = _agora(agora)
    ref = (ref or "").strip()[:120]
    item = _buscar_item(db, owner_id=dono, tipo="grifo", ref=ref)  # S-843
    if item is None:
        # S-028: cota so quando a linha vai nascer; atualizar item
        # existente nao chama isto, nao queima cota.
        if autorizar_nova is not None:
            autorizar_nova()
        item = ItemRevisao(owner_id=dono, tipo="grifo", ref=ref, criado_em=agora)
        db.add(item)
    item.titulo = (titulo or "")[:400]
    item.disciplina = (disciplina or "")[:120]
    item.topico = (topico or "")[:160]
    item.etapa = 0
    item.vencimento = agora  # entra na fila de hoje
    item.concluido = False
    item.atualizado_em = agora
    db.commit()
    _restaurar_datas_item(item, agora, agora)  # S-843
    return _item_out(item)


def concluir_item(db: Session, dono: str, item_id: int, agora=None) -> dict | None:
    agora = _agora(agora)
    item = _buscar_item(db, id=item_id, owner_id=dono)  # S-843
    if item is None:
        return None
    # S-369: repetir concluir (duplo toque/retry) antes de vencer nao
    # avanca etapa — mesma regra do registrar_acerto; sem a guarda,
    # 4 chamadas em segundos pulavam 1/3/7/15 e concluiam o card.
    # Ja concluido tambem nao mexe (legado etapa<3 avancava de novo).
    vencimento = _sem_tz(item.vencimento)  # S-387: aware/NULL
    item._concluido_bruto = (db.query(
        cast(ItemRevisao.concluido, String))
        .filter(ItemRevisao.id == item.id).scalar())  # S-679
    if _concluido_card(db, item) or (vencimento and vencimento > agora):
        return _item_out(item)
    item.atualizado_em = agora
    # S-320/S-532: base clampada — etapa negativa/fora de tipo
    # avancava p/ INTERVALOS[-1] ou derrubava o avanco
    item.etapa = _etapa_card(item.etapa)
    if item.etapa >= len(INTERVALOS) - 1:
        item.concluido = True
    else:
        item.etapa += 1
        item.concluido = False  # S-679: normaliza o texto legado
        item.vencimento = agora + timedelta(days=INTERVALOS[item.etapa])
    _vencimento = item.__dict__.get("vencimento")  # S-843
    db.commit()
    _restaurar_datas_item(item, _vencimento, agora)
    item._concluido_bruto = item.concluido  # S-679: valor novo manda
    return _item_out(item)


# ------------------------------------------------------------------- Hoje
def _fechar_fila(itens: list, meta_minutos) -> tuple[list, int]:
    """S-104: fecha a fila do Hoje na meta da conta, nao em 180
    fixos (conta de outro concurso com meta != 3h recebia plano
    errado). Sem meta cadastrada, 180 preserva o comportamento
    atual; o 1o item (revisao vencida) nunca e cortado fora."""
    teto = int(meta_minutos) if meta_minutos else 180
    total, fila_final = 0, []
    for item in itens:
        if fila_final and total >= teto:
            break
        if fila_final and total + item["minutos"] > teto:
            item = {**item, "minutos": max(10, teto - total)}
        fila_final.append(item)
        total += item["minutos"]
        if total >= teto:
            break
    return fila_final, total


def hoje(db: Session, dono: str, agora=None, tz_offset_minutos: int = -180,
         disciplina_do_dia: str = "", preset: str | None = None) -> dict:
    """Fila curta do dia, sem inventar meta para quem não definiu: revisões vencidas, grifos
    para revisar, tópico fraco, matéria do cronograma e tópico novo."""
    agora = _agora(agora)
    # P1.7: data/disciplina/questões de hoje no dia do aluno
    # (tz_offset_minutos=-180 = America/Fortaleza), como nas sessões.
    # Revisão vencida continua em UTC (instante, não dia civil).
    offset = timedelta(minutes=max(-720, min(int(tz_offset_minutos or 0), 840)))
    agora_local = agora + offset
    preset = preset_efetivo(db, dono, preset)
    fila_revisao = revisao_svc.fila(db, dono, agora, preset=preset)
    topicos = _dados_topicos(db, dono, agora, preset)
    outs = {(t["disciplina"], t["topico"]): _topico_out(t, agora)
            for t in topicos.values()}
    itens = []
    # 1) revisões vencidas agrupadas por tópico
    por_topico: dict[tuple[str, str], list[int]] = {}
    for q in fila_revisao["questoes"]:
        por_topico.setdefault((q["subject"], q["topic"]), []).append(q["id"])
    for (disciplina, topico), ids in sorted(
            por_topico.items(), key=lambda kv: -len(kv[1]))[:3]:
        itens.append({
            "tipo": "revisao", "titulo": f"Revisar {topico}",
            "disciplina": disciplina, "topico": topico,
            "motivo": (f"{len(ids)} questão errada com revisão vencida "
                       "(1/3/7/15 dias)." if len(ids) == 1 else
                       f"{len(ids)} questões erradas com revisão vencida "
                       "(1/3/7/15 dias)."),
            "minutos": min(40, max(10, len(ids) * 3)),
            "acao": {"tipo": "questoes", "ids": ids[:20],
                     "rotulo": f"Revisão · {topico}"},
        })
    # 2) grifos mandados para revisar e vencidos
    # S-264: mesmo filtro fora-do-edital da fila de revisão, antes do
    # teto de 10 do item (grifo previdenciário no preset dpe-pb não
    # entra nem ocupa vaga de grifo do edital). A mesma lista filtrada
    # alimenta o item e a contagem revisoes_hoje, mais abaixo.
    grifos_todos = [g for g in (db.query(ItemRevisao)
                    .options(defer(ItemRevisao.criado_em),  # S-843
                             defer(ItemRevisao.atualizado_em))
                    .filter(ItemRevisao.owner_id == dono,
                            ItemRevisao.tipo == "grifo",
                            _card_ativo(),  # S-679
                            ItemRevisao.vencimento <= agora)
                    .order_by(ItemRevisao.vencimento.asc()).all())
                    if not _fora_dpe(preset, _texto_legado(g.disciplina))]
    grifos = grifos_todos[:10]
    if grifos:
        itens.append({
            "tipo": "grifos", "titulo": "Revisar grifos marcados",
            # S-570: rotulo nao-texto vale vazio, sem derrubar o Hoje
            "disciplina": _texto_legado(grifos[0].disciplina),
            "topico": _texto_legado(grifos[0].topico),
            "motivo": f"{len(grifos)} grifos que você mandou para revisão.",
            "minutos": min(20, max(5, len(grifos) * 2)),
            "acao": {"tipo": "itens", "itens": [_item_out(g) for g in grifos]},
        })
    # 3) tópico fraco com dados (score baixo, sem revisão vencida já listada)
    fracos = [o for o in outs.values()
              if o["score"] is not None and o["tentativas"] >= 5
              and o["revisao_vencidas"] == 0]
    fracos.sort(key=lambda o: o["score"])
    if fracos and fracos[0]["score"] < 65:
        o = fracos[0]
        t = topicos[(o["disciplina"], o["topico"])]
        itens.append({
            "tipo": "topico_fraco", "titulo": f"Atacar {o['topico']}",
            "disciplina": o["disciplina"], "topico": o["topico"],
            "motivo": o["motivo"], "score": o["score"],
            "minutos": 30,
            "acao": {"tipo": "topico", "disciplina": o["disciplina"],
                     "topico": o["topico"]},
            "ids": t["question_ids"][:20],
        })
    # 4) matéria principal do dia: fonte única é o front (cronograma
    # vigente/concurso/explorar); grade por dia da semana é só reserva
    # para cliente antigo que não manda a disciplina.
    disciplina_dia = (disciplina_do_dia or "").strip()[:120] or (
        CRONOGRAMA_SEMANA.get(agora_local.weekday(), "")
        if preset == "dpe-pb" else "")
    concurso_conta = _concurso_da_conta(db, dono)
    materias_conta = _materias_da_conta(db, dono)
    if preset != "dpe-pb":
        # Sem matérias cadastradas nesta conta, nenhuma matéria do
        # acervo/outra conta vira "matéria do dia".
        if disciplina_dia and disciplina_dia not in materias_conta:
            disciplina_dia = ""
        if not disciplina_dia and materias_conta:
            # Mesma grade do front: só matérias da conta, deslocamento
            # pelo concurso/horas dela. Sem cadastro, continua vazio.
            partes = [concurso_conta.get(k) if isinstance(
                          concurso_conta.get(k), str) else ""
                      for k in ("nome", "cargo", "banca", "dataProva")]
            horas = _horas_dia_num(concurso_conta)
            if horas:
                partes.append(str(int(horas)) if horas.is_integer()
                              else str(horas))
            semente = "|".join(x for x in partes if x)
            h = 0
            for ch in semente:
                h = ((h << 5) - h + ord(ch)) & 0xFFFFFFFF
            grade = [materias_conta[(h % len(materias_conta) + i) % len(materias_conta)]
                     for i in range(7)]
            disciplina_dia = grade[agora_local.weekday()]
    _horas_meta = _horas_dia_num(concurso_conta)
    meta_minutos = int(round(_horas_meta * 60)) if _horas_meta else None
    candidatos = [o for o in outs.values()
                  if o["disciplina"] == disciplina_dia]
    if candidatos:
        candidatos.sort(key=lambda o: (o["score"] is None,
                                       o["score"] if o["score"] is not None else 0))
        o = next((c for c in candidatos
                  if not any(i["disciplina"] == c["disciplina"]
                             and i["topico"] == c["topico"] for i in itens)),
                 candidatos[0])
        if not any(i["disciplina"] == o["disciplina"]
                   and i["topico"] == o["topico"] for i in itens):
            itens.append({
                "tipo": "cronograma",
                "titulo": f"{disciplina_dia}: {o['topico']}",
                "disciplina": o["disciplina"], "topico": o["topico"],
                "motivo": "Matéria principal do cronograma de hoje."
                          + (f" Pontuação {o['score']}." if o["score"] is not None
                             else " Ainda sem prática neste tópico."),
                "score": o["score"], "minutos": 50,
                "acao": {"tipo": "topico", "disciplina": o["disciplina"],
                         "topico": o["topico"]},
            })
    # 5) Português de manutenção (30 min do dia normal), se houver questões
    portugues = [o for o in outs.values()
                 if preset == "dpe-pb" and o["disciplina"] == "Língua Portuguesa"]
    # S-264: se Português já entrou (matéria do dia, revisão vencida
    # ou tópico fraco), a manutenção não duplica a disciplina/tópico.
    if portugues and not any(i["disciplina"] == "Língua Portuguesa"
                             for i in itens):
        portugues.sort(key=lambda o: (o["score"] is None,
                                      o["score"] if o["score"] is not None else 0))
        o = portugues[0]
        itens.append({
            "tipo": "portugues", "titulo": f"Português: {o['topico']}",
            "disciplina": o["disciplina"], "topico": o["topico"],
            "motivo": "30 min de Português do dia normal"
                      + (f" · pontuação {o['score']}." if o["score"] is not None
                         else " · ainda sem prática neste tópico."),
            "score": o["score"], "minutos": 30,
            "acao": {"tipo": "topico", "disciplina": o["disciplina"],
                     "topico": o["topico"]},
        })
    # fecha dentro da meta da conta (horasDia); sem meta, 180 como
    # antes. Corta o rabo, nunca a revisão vencida (1º item fica).
    # S-331: sem itens[:6] — o corte fixo derrubava o Portugues de
    # manutencao (7o item) mesmo com o total abaixo da meta; quem
    # fecha na meta e o _fechar_fila.
    fila_final, total = _fechar_fila(itens, meta_minutos)
    # indicadores do topo (dados reais; sem dado = None, nunca inventado)
    semana = agora - timedelta(days=7)
    # S-253: mesmo recorte de /stats (S-173) — tentativa de questao
    # arquivada ou em curadoria nao entra nos indicadores do Hoje.
    # S-703: flags pelo CAST -- needs_review/arquivada="true" em
    # texto nao casavam o isnot(True) e curadoria entrava nos
    # indicadores; is_correct="false" contava acerto e lixo
    # entrava no total (padrao S-641/S-692).
    # S-818: created_at pelo CAST + data parseada (padrao
    # S-768) -- cru, o ilegivel estourava os indicadores.
    tentativas = [(elapsed, ok, revisao_svc._data_legada(criada_em))
                  for elapsed, ok, criada_em in (
                  db.query(Attempt.elapsed_seconds,
                           cast(Attempt.is_correct, String),
                           cast(Attempt.created_at, String))
                  .join(Question, Question.id == Attempt.question_id)
                  .filter(Attempt.owner_id == dono,
                          _flag_texto(Attempt.is_correct).in_(
                              ("true", "1", "sim", "false", "0",
                               "nao", "não")),
                          _flag_nao_afirmativa(Question.needs_review),
                          _flag_nao_afirmativa(Question.arquivada)).all())]
    segundos_semana = sum(min(max(_segundos_legado(t[0]), 0), 600)
                          for t in tentativas  # S-523
                          if t[2] and _sem_tz(t[2]) >= semana)  # S-387
    # Sessões do cronômetro gravadas no servidor: quando existem, são a
    # fonte dos minutos (o tempo por tentativa é só estimativa). Usa o
    # maior dos dois para não somar o mesmo estudo duas vezes.
    from . import sessoes_estudo as _sessoes
    resumo_sessoes = _sessoes.resumo(db, dono, tz_offset_minutos=tz_offset_minutos, agora=agora)
    segundos_sessoes_semana = resumo_sessoes["segundos_semana"]
    segundos_semana = max(segundos_semana, segundos_sessoes_semana)
    hoje_data = agora_local.date()
    questoes_hoje = sum(1 for t in tentativas
                        if t[2] and (_sem_tz(t[2]) + offset).date() == hoje_data)
    acertos = sum(1 for t in tentativas
                  if revisao_svc._bool_legado(t[1]) is True)  # S-703
    # S-264: contagem da mesma lista filtrada do item (passo 2),
    # total vencido do edital — não o teto de 10 exibido.
    grifos_vencidos = len(grifos_todos)
    disciplinas = []
    for disciplina in sorted({_disciplina_edital(preset, o["disciplina"]) for o in outs.values()}):
        itens_d = [o for o in outs.values() if _disciplina_edital(preset, o["disciplina"]) == disciplina]
        com_score = [o["score"] for o in itens_d if o["score"] is not None]
        disciplinas.append({
            "disciplina": disciplina,
            "topicos": sum(1 for o in itens_d if not o["a_classificar"]),
            "topicos_total": len(itens_d),
            "questoes": sum(o["questoes"] for o in itens_d),
            "questoes_sem_topico": sum(o["questoes"] for o in itens_d
                                       if o["a_classificar"]),
            "tentativas": sum(o["tentativas"] for o in itens_d),
            "acertos": sum(o["acertos"] for o in itens_d),
            "erros": sum(o["erros"] for o in itens_d),
            "respondidas": sum(o["respondidas"] for o in itens_d),
            "topicos_com_pratica": sum(1 for o in itens_d
                                       if not o["a_classificar"]
                                       and o["tentativas"] > 0),
            "topicos_concluidos": sum(1 for o in itens_d
                                      if not o["a_classificar"]
                                      and o["score"] is not None and o["score"] >= 65),
            "score_medio": round(sum(com_score) / len(com_score)) if com_score else None,
            "revisao_vencidas": sum(o["revisao_vencidas"] for o in itens_d),
        })
    return {
        "disciplinas": disciplinas,
        "indicadores": {
            "revisoes_hoje": fila_revisao["vencidas"] + grifos_vencidos,
            "minutos_semana": round(segundos_semana / 60),
            "minutos_hoje_sessoes": resumo_sessoes["minutos_hoje"],
            "minutos_semana_sessoes": resumo_sessoes["minutos_semana"],
            "sessao_em_andamento": resumo_sessoes["em_andamento"],
            "questoes_hoje": questoes_hoje,
            "acerto_pct": round(acertos / len(tentativas) * 100) if tentativas else None,
            "tentativas": len(tentativas),
        },
        "data": agora_local.date().isoformat(),
        "disciplina_do_dia": disciplina_dia,
        "meta_minutos": meta_minutos,  # só a meta cadastrada nesta conta; sem cadastro, None
        "total_estimado": total,
        "revisoes_vencidas": fila_revisao["vencidas"],
        "proxima_revisao": fila_revisao["proxima"],
        "itens": fila_final,
    }


# ------------------------------------------------------------- busca global
def busca(db: Session, dono: str, termo: str, limite: int = 8, preset: str | None = None) -> dict:
    termo = (termo or "").strip()
    if len(termo) < 2:
        return {"termo": termo, "questoes": [], "anotacoes": [],
                "mapas": [], "leis": [], "topicos": []}
    alvo = _sem_acento(termo)
    preset = preset_efetivo(db, dono, preset)
    questoes = []
    _enunciados_vistos: set = set()
    for q in (db.query(Question)
              .filter(Question.owner_id.in_(_owners(db, dono)),
                      _flag_nao_afirmativa(Question.needs_review),
                      _flag_nao_afirmativa(Question.arquivada))
              .order_by(Question.id.asc()).all()):
        # S-309: disciplina efetiva (prefixo explicito manda), padrao
        # S-009 — subject gravado contaminado nao filtra, nao casa e
        # nao rotula a busca (previdenciario pelo prefixo vazava como
        # Constitucional no preset; a inversa sumia).
        # S-570: campo nao-texto vale vazio antes de corrigir/casar
        subj_ef, top_ef = curadoria.corrigir_disciplina(
            _texto_legado(q.subject), _texto_legado(q.topic),
            _texto_legado(q.statement))
        if _fora_dpe(preset, subj_ef):
            continue
        if alvo in _sem_acento(
                f"{subj_ef} {top_ef} {_texto_legado(q.statement)}"):
            _chave = _banco.chave_enunciado(_texto_legado(q.statement))
            if _chave and _chave in _enunciados_vistos:
                continue
            _enunciados_vistos.add(_chave)
            # topico igual à disciplina vira "Idoso - Idoso" na tela
            _topico = "" if (top_ef or "").strip().lower() == (subj_ef or "").strip().lower() else top_ef
            questoes.append({"id": q.id, "disciplina": subj_ef,
                             "topico": _topico,
                             "trecho": _texto_legado(q.statement)[:220]})
            if len(questoes) >= limite:
                break
    anotacoes, grupos = [], set()
    for d in (db.query(DestaqueTexto)
              .filter(DestaqueTexto.owner_id == dono)
              .order_by(DestaqueTexto.atualizado_em.desc()).limit(3000).all()):
        # S-570: apoio nao-texto vale vazio no casamento e na saida
        grupo = _texto_legado(d.grupo) or _texto_legado(d.client_id)
        if grupo in grupos:
            continue
        if _fora_dpe(preset, _texto_legado(d.rotulo)):
            continue
        if alvo in _sem_acento(f"{_texto_legado(d.texto)} "
                               f"{_texto_legado(d.nota)} "
                               f"{_texto_legado(d.rotulo)}"):
            grupos.add(grupo)
            anotacoes.append(_anotacao_out(d, 220, 160))
            if len(anotacoes) >= limite:
                break
    mapas = [_mapa_out(m)  # S-570
             for m in db.query(MapaMental)
             .filter(MapaMental.owner_id == dono).all()
             if not _fora_dpe(preset, _texto_legado(m.disciplina))
             and alvo in _sem_acento(
                 f"{_texto_legado(m.titulo)} "
                 f"{_texto_legado(m.nome_original)} "
                 f"{_texto_legado(m.disciplina)}")][:limite]
    leis, leis_vistas = [], set()
    # Ciclo 52: lei do acervo so com direito; lei propria do dono entra.
    for row in db.query(LegalText).filter(LegalText.owner_id == dono).all():
        titulo = getattr(row, "titulo", "") or row.key
        if alvo in _sem_acento(titulo) or alvo in _sem_acento(_texto_legado(row.content)):
            leis.append({"key": row.key, "titulo": titulo, "trecho": "", "linha": None})
    textos = {row.key: row for row in db.query(LegalText)
              .filter(LegalText.owner_id == OWNER_ACERVO).all()} if _banco.acervo_visivel(db, dono) else {}
    for grupo in (lei_seca.CATALOG if textos or _banco.acervo_visivel(db, dono) else []):
        for entrada in grupo["topics"]:
            titulo = entrada["title"]
            # S-348: a CF esta em 3 entradas do catalogo (cf88, cf88,
            # cf88-b) e a LC 80 em 2 — mesmo texto nao repete resultado
            # nem come o limite. So marca vista quando casa: titulo da
            # entrada irma pode casar o que o da primeira nao casou.
            canonica = "cf88" if entrada["key"] == "cf88-b" else entrada["key"]
            if canonica in leis_vistas:
                continue
            if alvo in _sem_acento(titulo):
                leis_vistas.add(canonica)
                leis.append({"key": entrada["key"], "titulo": titulo,
                             "trecho": "", "linha": None})
                continue
            # cf88/cf88-b compartilham a mesma cópia guardada
            row = textos.get(canonica)
            if row and _texto_legado(row.content):  # S-570
                # linha = índice do parágrafo lógico (mesmo reflow da tela
                # da lei), para a rolagem cair no trecho, não no topo
                paragrafos = lei_seca.reflow_text(
                    _texto_legado(row.content)).split("\n")
                for idx, paragrafo in enumerate(paragrafos):
                    if alvo in _sem_acento(paragrafo):
                        leis_vistas.add(canonica)
                        leis.append({"key": entrada["key"], "titulo": titulo,
                                     "linha": idx,
                                     "trecho": paragrafo[:260]})
                        break
            if len(leis) >= limite:
                break
        if len(leis) >= limite:
            break
    agora = _agora()
    topicos = []
    for t in _dados_topicos(db, dono, agora, preset).values():
        if alvo in _sem_acento(f"{t['disciplina']} {t['topico']}"):
            topicos.append(_topico_out(t, agora))
            if len(topicos) >= limite:
                break
    return {"termo": termo, "questoes": questoes, "anotacoes": anotacoes,
            "mapas": mapas, "leis": leis[:limite], "topicos": topicos}


# Índice da busca global: o cliente pré-carrega uma vez e busca local
# (instantâneo, sem esperar o servidor a cada tecla). Cache de
# processo por dono (3 min) para o pré-carregamento não varrer o
# banco inteiro a cada abertura do site.
_INDICE_CACHE: dict = {}
_INDICE_TTL = 180
# S-033: teto de entradas. Sem ele, cada id de visitante novo forcava
# a montagem completa do indice e deixava uma entrada guardada para
# sempre (o TTL so e conferido ao reler a mesma chave) — memoria do
# processo crescendo sem limite. Ao guardar: purga as vencidas e, se
# ainda estiver no teto, sai a mais antiga.
_INDICE_CACHE_MAX = 32

def _digital_indice(db: Session, dono: str) -> tuple:
    # S-174 (L10): impressao digital barata do que o indice mostra.
    # Escrita (importar/apagar/responder/destaque/mapa/lei atualizada)
    # muda a digital e o indice remonta na hora, sem esperar o TTL;
    # sem escrita, sao so agregados indexados, bem mais baratos que
    # remontar questoes + reflow de todas as leis.
    donos = _owners(db, dono)
    q = db.query(func.count(Question.id), func.max(Question.id)).filter(
        Question.owner_id.in_(donos)).one()
    q_arq = db.query(func.count(Question.id)).filter(
        Question.owner_id.in_(donos),
        _flag_afirmativa(Question.arquivada)).scalar()  # S-691
    q_rev = db.query(func.count(Question.id)).filter(
        Question.owner_id.in_(donos),
        _flag_afirmativa(Question.needs_review)).scalar()
    a = db.query(func.count(Attempt.id), func.max(Attempt.id)).filter(
        Attempt.owner_id == dono).one()
    d = db.query(func.count(DestaqueTexto.id),
                 func.max(DestaqueTexto.atualizado_em)).filter(
        DestaqueTexto.owner_id == dono).one()
    m = db.query(func.count(MapaMental.id), func.max(MapaMental.id)).filter(
        MapaMental.owner_id == dono).one()
    leis = db.query(func.count(LegalText.id),
                    func.max(LegalText.fetched_at)).filter(
        LegalText.owner_id == OWNER_ACERVO).one()
    return (tuple(donos), q, q_arq, q_rev, a, d, m, leis)


def indice_busca(db: Session, dono: str, preset: str | None = None) -> dict:
    agora = time.monotonic()
    preset = preset_efetivo(db, dono, preset)
    chave_cache = (dono, preset)
    digital = _digital_indice(db, dono)
    guardado = _INDICE_CACHE.get(chave_cache)
    if (guardado and agora - guardado[0] < _INDICE_TTL
            and guardado[2] == digital):
        return guardado[1]
    questoes, vistos = [], set()
    for q in (db.query(Question)
              .filter(Question.owner_id.in_(_owners(db, dono)),
                      _flag_nao_afirmativa(Question.needs_review),
                      _flag_nao_afirmativa(Question.arquivada))
              .order_by(Question.id.asc()).all()):
        # S-309: disciplina efetiva (prefixo explicito manda), padrao
        # S-009 — igual a busca: subject cru nao filtra nem rotula.
        # S-570: campo nao-texto vale vazio antes de corrigir/casar
        subj_ef, top_ef = curadoria.corrigir_disciplina(
            _texto_legado(q.subject), _texto_legado(q.topic),
            _texto_legado(q.statement))
        if _fora_dpe(preset, subj_ef):
            continue
        chave = _banco.chave_enunciado(_texto_legado(q.statement))
        if chave and chave in vistos:
            continue
        vistos.add(chave)
        topico = "" if (top_ef or "").strip().lower() == (subj_ef or "").strip().lower() else top_ef
        questoes.append({"id": q.id, "disciplina": subj_ef,
                         "topico": topico,
                         "trecho": _texto_legado(q.statement)[:220]})
    anotacoes, grupos = [], set()
    for d in (db.query(DestaqueTexto)
              .filter(DestaqueTexto.owner_id == dono)
              .order_by(DestaqueTexto.atualizado_em.desc()).limit(1000).all()):
        # S-570: apoio nao-texto vale vazio no casamento e na saida
        if _fora_dpe(preset, _texto_legado(d.rotulo)):
            continue
        grupo = _texto_legado(d.grupo) or _texto_legado(d.client_id)
        if grupo in grupos:
            continue
        grupos.add(grupo)
        anotacoes.append(_anotacao_out(d, 220, 160))
    mapas = [_mapa_out(m)  # S-570
             for m in db.query(MapaMental)
             .filter(MapaMental.owner_id == dono).all()
             if not _fora_dpe(preset, _texto_legado(m.disciplina))]
    leis, paragrafos_indexados = [], set()
    for row in db.query(LegalText).filter(LegalText.owner_id == dono).all():
        leis.append({"key": row.key, "titulo": getattr(row, "titulo", "") or row.key,
                     "trecho": "", "linha": None})
    _direito_acervo = _banco.acervo_visivel(db, dono)
    textos = {row.key: row for row in db.query(LegalText)
              .filter(LegalText.owner_id == OWNER_ACERVO).all()} if _direito_acervo else {}
    for grupo in (lei_seca.CATALOG if _direito_acervo else []):
        for entrada in grupo["topics"]:
            if len(leis) >= 8000:
                break  # S-455: teto vale tambem p/ titulo seguinte
            titulo = entrada["title"]
            leis.append({"key": entrada["key"], "titulo": titulo,
                         "trecho": "", "linha": None})
            # S-348: paragrafos uma vez por chave canonica — a CF em 3
            # entradas triplicava no indice, estourava o teto de 8.000
            # e truncava as leis seguintes. Titulo de cada entrada
            # continua (navegacao por materia).
            canonica = "cf88" if entrada["key"] == "cf88-b" else entrada["key"]
            if canonica in paragrafos_indexados:
                continue
            paragrafos_indexados.add(canonica)
            row = textos.get(canonica)
            if row and _texto_legado(row.content):  # S-570
                for idx, paragrafo in enumerate(
                        lei_seca.reflow_text(
                            _texto_legado(row.content)).split("\n")):
                    # S-455: cortar no meio da lei — conferir o teto
                    # so depois dela deixava lei grande entrar inteira.
                    if len(leis) >= 8000:
                        break
                    if paragrafo.strip():
                        leis.append({"key": entrada["key"], "titulo": titulo,
                                     "linha": idx, "trecho": paragrafo[:220]})
            if len(leis) >= 8000:
                break
        if len(leis) >= 8000:
            break
    agora_dt = _agora()
    topicos = [_topico_out(t, agora_dt)
               for t in _dados_topicos(db, dono, agora_dt, preset).values()]
    dados = {"questoes": questoes, "anotacoes": anotacoes, "mapas": mapas,
             "leis": leis, "leis_truncadas": len(leis) >= 8000,
             "topicos": topicos}
    for chave, entrada in list(_INDICE_CACHE.items()):
        if agora - entrada[0] >= _INDICE_TTL:
            del _INDICE_CACHE[chave]
    while len(_INDICE_CACHE) >= _INDICE_CACHE_MAX:
        del _INDICE_CACHE[min(_INDICE_CACHE, key=lambda c: _INDICE_CACHE[c][0])]
    _INDICE_CACHE[chave_cache] = (agora, dados, digital)
    return dados
