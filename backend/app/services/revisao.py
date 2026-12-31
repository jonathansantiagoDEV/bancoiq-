"""Revisão espaçada + estatísticas por assunto.

Regra da fila (simples e previsível para o aluno):
- Errou (ou estourou o tempo): entra/volta para a fila vencendo em 1 dia.
- Acertou com a revisão vencida: avança o intervalo — 1 -> 3 -> 7 -> 15 dias.
- Acertou vencida no intervalo de 15 dias: conclui e sai da fila.
- Errou na revisão: reinicia para 1 dia.
- Acertou antes de vencer (ex.: refazer na mesma sessão): não avança nem
  sai da fila — a revisão programada continua valendo, para não "pular"
  o espaçamento decorando a resposta recém-vista.
- Questão nunca errada não entra na fila só por acertar.

Questões erradas antes desta versão entram na fila pela última tentativa:
se a última resposta foi erro e ainda não há linha na fila, ela é criada
vencendo 1 dia depois daquele erro (ou hoje, se já passou).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, cast
from sqlalchemy.orm import Session, defer

from ..models import Attempt, Question, RevisaoEspacada
from . import curadoria

INTERVALOS = [1, 3, 7, 15]  # dias, por etapa (S-302: indice sempre clampado 0..3, etapa legada negativa nao indexa do fim)
MIN_TENTATIVAS_ASSUNTO = 5  # abaixo disso o assunto é "poucos dados"


def _sem_tz(valor: datetime | None) -> datetime | None:
    # S-428: Postgres timestamptz volta aware; o relogio interno e
    # naive UTC (classe S-387). Normaliza p/ naive UTC antes de
    # comparar, senao TypeError derruba fila/registro/backfill.
    if valor is not None and valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # S-568: aware no extremo do calendario estoura a
            # conversao p/ UTC; vale o limite (max/min), nunca 500.
            return (datetime.max if valor.utcoffset() < timedelta(0)
                    else datetime.min)
    return valor


def _agora(agora: datetime | None) -> datetime:
    return _sem_tz(agora) or datetime.utcnow()


def _data_legada(valor) -> datetime | None:
    """S-768: vencimento/created_at legados em texto/BLOB. Texto
    parseavel vale a data; resto vale None (sem data provavel) --
    o load cru pelo ORM estourava no processor DateTime e a fila
    inteira respondia 500 para sempre (padrao S-757)."""
    if isinstance(valor, datetime):
        return _sem_tz(valor)
    if isinstance(valor, bytes):
        valor = valor.decode("utf-8", "ignore")
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip().replace("Z", "+00:00")
    try:
        return _sem_tz(datetime.fromisoformat(texto))
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(valor.strip(), fmt)
            except ValueError:
                continue
    return None


def _etapa(valor) -> int:
    """S-520: etapa legada NULL/texto/NaN (coluna antiga sem NOT
    NULL/tipo forte) derrubava fila/registro no clamp cru
    max(0, min(etapa, 3)) — S-302/S-320 cobriram negativa/gigante,
    nao NULL. Texto numerico vale como numero (padrao S-509);
    lixo vale 0 (primeiro intervalo), clampada em 0..3."""
    if isinstance(valor, bool):
        numero = 0
    elif isinstance(valor, int):
        numero = valor
    elif isinstance(valor, float):
        numero = int(valor) if valor == valor \
            and abs(valor) != float("inf") else 0
    elif isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        numero = int(texto) if digitos.isascii() and digitos.isdigit() \
            and len(digitos) <= 18 else 0
    else:
        numero = 0
    return max(0, min(numero, len(INTERVALOS) - 1))


def _contador_legado(valor) -> int:
    """S-534: erros/acertos_seguidos legados fora de tipo (texto
    "abc", NaN float) derrubavam registrar_resultado na soma crua
    ((erros or 0) + 1) e saiam crus na fila. Texto numerico vale
    como numero (padrao S-509/S-520); lixo/bool vale 0, contador
    nunca negativo."""
    if isinstance(valor, bool) or valor is None:
        numero = 0
    elif isinstance(valor, int):
        numero = valor
    elif isinstance(valor, float):
        numero = int(valor) if valor == valor \
            and abs(valor) != float("inf") else 0
    elif isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        numero = int(texto) if digitos.isascii() and digitos.isdigit() \
            and len(digitos) <= 18 else 0
    else:
        numero = 0
    return max(0, numero)


def _texto(valor) -> str:
    """S-544: campo nao-texto legado (BLOB/int) vale vazio, nunca
    derruba a fila com TypeError/AttributeError (classe S-510)."""
    return valor if isinstance(valor, str) else ""


def _ano_legado(valor) -> int | None:
    """S-544: year em texto numerico vale como numero; lixo vira
    None (sem inventar ano), como no pacote offline (S-510)."""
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


def _bool_legado(valor) -> bool | None:
    """S-595: booleano legado fora de 0/1 ("false"/"true" em texto,
    2/-1 de coluna antiga sem tipo forte) lido pelo ORM vira True
    sempre (bool("false")), entao a leitura e pelo CAST p/ texto
    da coluna e este helper decide: afirmativo/negativo explicito
    vale, o resto (2, lixo, NULL) vale None — sem gabarito/fila
    provavel, nunca acerto inventado (padrao S-569)."""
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


def _respondivel(q: Question) -> bool:
    """S-186: so entra na fila exibida questao que da para responder
    e acertar: enunciado com texto, gabarito em A-E (minuscula
    normaliza, como S-183/S-185) e alternativa do gabarito com
    texto. Legada fora disso ficava vencida para sempre, porque
    responder vira is_correct=None e a fila nunca avanca.
    S-544: idem nao-texto (BLOB/int), sem .strip() cru."""
    if not _texto(q.statement).strip():
        return False
    gab = _texto(q.correct_option).strip().upper()
    if gab not in tuple("ABCDE"):
        return False
    return bool(_texto(getattr(q, f"option_{gab.lower()}", "")).strip())


def registrar_resultado(db: Session, dono: str, question_id: int,
                        acertou: bool | None, agora: datetime | None = None) -> dict | None:
    """Atualiza a fila a partir de uma resposta. Não commita (quem chama
    commita junto com a tentativa). Retorna um resumo para a tela ou None
    quando a resposta não mexe na fila (sem gabarito, ou acerto de questão
    que nunca esteve na fila)."""
    if acertou is None:
        return None
    agora = _agora(agora)
    # S-768: datas pelo CAST/defer -- vencimento ilegivel nao pode
    # estourar no load da linha (ver _data_legada).
    linha = (db.query(RevisaoEspacada)
             .options(defer(RevisaoEspacada.vencimento),
                      defer(RevisaoEspacada.criado_em),
                      defer(RevisaoEspacada.atualizado_em))
             .filter_by(owner_id=dono, question_id=question_id).first())
    if not acertou:
        if linha is None:
            linha = RevisaoEspacada(owner_id=dono, question_id=question_id,
                                    vencimento=agora + timedelta(days=INTERVALOS[0]))
            db.add(linha)
        linha.etapa = 0
        linha.vencimento = agora + timedelta(days=INTERVALOS[0])
        linha.acertos_seguidos = 0
        linha.erros = _contador_legado(linha.erros) + 1  # S-534
        linha.concluida = False
        linha.atualizado_em = agora
        return {"na_fila": True, "etapa": 0, "intervalo_dias": INTERVALOS[0],
                "vencimento": linha.vencimento.isoformat(), "concluida": False,
                "mensagem": "Entrou na revisão espaçada: volta amanhã."}
    # acertou
    if linha is None:
        return None
    # S-595: concluida pelo CAST (ORM le "false" como True e o
    # acerto vencido nunca avancava a fila).
    _concluida = db.query(cast(RevisaoEspacada.concluida, String)) \
        .filter(RevisaoEspacada.id == linha.id).scalar()
    if _bool_legado(_concluida) is True:
        return None
    venc = _data_legada(db.query(cast(RevisaoEspacada.vencimento, String))
                        .filter(RevisaoEspacada.id == linha.id).scalar())
    if venc is not None and venc > agora:
        return {"na_fila": True, "etapa": _etapa(linha.etapa),
                "intervalo_dias": INTERVALOS[_etapa(linha.etapa)],
                "vencimento": venc.isoformat(), "concluida": False,
                "mensagem": "Acertou, mas a revisão programada continua valendo."}
    linha.acertos_seguidos = _contador_legado(linha.acertos_seguidos) + 1  # S-534
    linha.atualizado_em = agora
    # S-320: base clampada — etapa negativa avancava p/ INTERVALOS[-1]
    # S-520: idem NULL/texto legado, via _etapa
    linha.etapa = _etapa(linha.etapa)
    if linha.etapa >= len(INTERVALOS) - 1:
        linha.concluida = True
        return {"na_fila": False, "etapa": linha.etapa, "intervalo_dias": INTERVALOS[-1],
                "vencimento": venc.isoformat() if venc else "", "concluida": True,
                "mensagem": "Revisão concluída: essa questão saiu da fila. 🎉"}
    linha.etapa += 1
    linha.vencimento = agora + timedelta(days=INTERVALOS[linha.etapa])
    return {"na_fila": True, "etapa": linha.etapa,
            "intervalo_dias": INTERVALOS[linha.etapa],
            "vencimento": linha.vencimento.isoformat(), "concluida": False,
            "mensagem": f"Boa! Próxima revisão em {INTERVALOS[linha.etapa]} dias."}


def garantir_fila(db: Session, dono: str, agora: datetime | None = None) -> int:
    """Backfill preguiçoso e idempotente: questão cuja ÚLTIMA tentativa foi
    erro e que ainda não tem linha na fila entra vencendo 1 dia após o erro
    (ou agora, se já venceu). Não ressuscita questão concluída nem mexe em
    quem já está na fila. Retorna quantas entraram."""
    agora = _agora(agora)
    # S-595: is_correct pelo CAST (idem concluida acima): erro
    # gravado "false" lia True e nunca entrava na fila.
    rows = (db.query(Attempt.question_id,
                     cast(Attempt.is_correct, String),
                     cast(Attempt.created_at, String),  # S-768
                     Attempt.id)
            .filter(Attempt.owner_id == dono, Attempt.is_correct.isnot(None))
            .all())
    # S-247: ultima tentativa e pela DATA da resposta, nao pela
    # ordem de chegada (id): sync offline tardio gravava erro antigo
    # com id maior e a fila nascia de um erro ja superado (ou nao
    # nascia de erro recente que chegou antes do acerto antigo).
    ultima: dict[int, tuple[bool, datetime]] = {}
    chave_ultima: dict[int, tuple] = {}
    erros_por_questao: dict[int, int] = {}
    for qid, ok_bruto, quando, attempt_id in rows:
        ok = _bool_legado(ok_bruto)
        if ok is None:
            continue  # S-595: sem acerto/erro provavel, fora da fila
        if not ok:
            erros_por_questao[qid] = erros_por_questao.get(qid, 0) + 1
        quando = _data_legada(quando)  # S-768
        chave = (quando or datetime.min, attempt_id or 0)
        if qid not in chave_ultima or chave > chave_ultima[qid]:
            chave_ultima[qid] = chave
            ultima[qid] = (bool(ok), quando or agora)
    existentes = {qid for (qid,) in db.query(RevisaoEspacada.question_id)
                  .filter(RevisaoEspacada.owner_id == dono).all()}
    novas = 0
    for qid, (ok, quando) in ultima.items():
        if ok or qid in existentes:
            continue
        # S-248: era min(...): erro recente entrava ja vencido e erro
        # antigo gravava vencimento no passado. Regra documentada:
        # vence 1 dia apos o erro, ou agora se esse prazo ja passou.
        try:
            venc = max(quando + timedelta(days=INTERVALOS[0]), agora)
        except OverflowError:
            # S-556: erro legado no fim do calendario (9999-12-31)
            # + 1 dia estoura; vencimento vale a propria data
            # (futura, nao vencida), nunca 500 na fila/Hoje.
            venc = max(quando, agora)
        db.add(RevisaoEspacada(owner_id=dono, question_id=qid, etapa=0,
                               vencimento=venc, acertos_seguidos=0,
                               erros=erros_por_questao.get(qid, 1),
                               concluida=False, criado_em=agora, atualizado_em=agora))
        novas += 1
    if novas:
        db.commit()
    return novas


def fila(db: Session, dono: str, agora: datetime | None = None, preset: str | None = None) -> dict:
    """Fila do dono: vencidas (para revisar hoje) + total ativo + próxima."""
    agora = _agora(agora)
    garantir_fila(db, dono, agora)
    # S-595: concluida pelo CAST e filtro no Python — "true" em
    # texto nao casa is_(True) no SQL e a concluida voltava para
    # a fila ativa (e sumia das concluidas).
    # S-631: needs_review/arquivada em texto ('true') nao casavam
    # o isnot(True) e questao em curadoria/arquivada entrava na
    # fila; pelo CAST p/ texto, so afirmativa explicita exclui.
    # S-768: vencimento pelo CAST + defer das datas -- texto
    # ilegivel nao estoura no load; sem data provavel conta
    # vencida, igual ao NULL de antes.
    linhas = (db.query(RevisaoEspacada, Question,
                       cast(RevisaoEspacada.concluida, String),
                       cast(Question.needs_review, String),
                       cast(Question.arquivada, String),
                       cast(RevisaoEspacada.vencimento, String))
              .options(defer(RevisaoEspacada.vencimento),
                       defer(RevisaoEspacada.criado_em),
                       defer(RevisaoEspacada.atualizado_em),
                       defer(Question.created_at))
              .join(Question, Question.id == RevisaoEspacada.question_id)
              .filter(RevisaoEspacada.owner_id == dono)
              .order_by(RevisaoEspacada.vencimento.asc(), RevisaoEspacada.id.asc())
              .all())
    vencidas, proximas = [], []
    excluidas_invalidas = 0
    # S-424: copia pessoal + copia da base (mesmo enunciado) sao
    # uma revisao so, igual ao cockpit (S-343/S-378): ativa vence
    # concluida (a lista de ativas vem primeiro, vencimento mais
    # antigo primeiro) e concluida nao dobra. So marca vista quem
    # entrou: gemea valida de copia invalida/fora do edital entra.
    _vistas: set = set()
    _vistas_invalidas: set = set()
    for (linha, q, concluida_bruta, curadoria_bruta, arquivada_bruta,
         vencimento_bruto) in linhas:
        if _bool_legado(concluida_bruta) is True:
            continue
        if _bool_legado(curadoria_bruta) is True \
                or _bool_legado(arquivada_bruta) is True:
            continue  # S-631: curadoria/arquivada afirmativa fora
        # S-009: disciplina efetiva (prefixo explicito manda), igual as
        # outras telas — subject gravado contaminado nao decide a fila.
        # S-544: nao-texto vale vazio antes de canonizar/normalizar
        subj_ef, top_ef = curadoria.corrigir_disciplina(
            _texto(q.subject), _texto(q.topic), _texto(q.statement))
        if preset == "dpe-pb" and curadoria.fora_do_edital_dpe(subj_ef):
            continue  # fora do edital DPE-PB: fora da fila exibida, dado intacto
        _chave = curadoria.norm(_texto(q.statement))
        if _chave and _chave in _vistas:
            continue  # S-424: gemea ja contada
        if not _respondivel(q):
            if not (_chave and _chave in _vistas_invalidas):
                excluidas_invalidas += 1  # S-186: impossivel de acertar
                if _chave:
                    _vistas_invalidas.add(_chave)
            continue
        if _chave:
            _vistas.add(_chave)
        _venc = _data_legada(vencimento_bruto)  # S-768
        item = {
            "id": q.id, "subject": curadoria.disciplina_canonica(subj_ef),
            "topic": curadoria.topico_canonico(subj_ef, top_ef),
            "statement": _texto(q.statement),  # S-544
            "etapa": _etapa(linha.etapa),
            "intervalo_dias": INTERVALOS[_etapa(linha.etapa)],
            "vencimento": _venc.isoformat() if _venc else "",  # S-768
            "erros": _contador_legado(linha.erros),  # S-534
            "acertos_seguidos": _contador_legado(linha.acertos_seguidos),
            # selo oficial continua visível na revisão
            "fonte": _texto(q.fonte), "nivel": _texto(q.nivel),
            "exam_board": _texto(q.exam_board),
            "year": _ano_legado(q.year),  # S-544
            "orgao": _texto(q.orgao), "cargo": _texto(q.cargo),
        }
        (vencidas if _venc is None or _venc <= agora else proximas).append(item)
    # S-177 (L20): concluidas com os MESMOS filtros da fila exibida
    # (arquivada/curadoria/fora-do-edital no preset nao contam) —
    # antes contava toda linha concluida e divergia de total_fila.
    concluidas = 0
    for _linha, q, concluida_bruta, curadoria_bruta, arquivada_bruta in (
            db.query(RevisaoEspacada, Question,
                     cast(RevisaoEspacada.concluida, String),
                     cast(Question.needs_review, String),
                     cast(Question.arquivada, String))  # S-631
            .options(defer(RevisaoEspacada.vencimento),  # S-768
                     defer(RevisaoEspacada.criado_em),
                     defer(RevisaoEspacada.atualizado_em),
                     defer(Question.created_at))
            .join(Question, Question.id == RevisaoEspacada.question_id)
            .filter(RevisaoEspacada.owner_id == dono).all()):
        if _bool_legado(concluida_bruta) is not True:
            continue
        if _bool_legado(curadoria_bruta) is True \
                or _bool_legado(arquivada_bruta) is True:
            continue  # S-631: idem fila ativa
        if preset == "dpe-pb" and curadoria.fora_do_edital_dpe(
                curadoria.corrigir_disciplina(_texto(q.subject),
                                              _texto(q.topic),
                                              _texto(q.statement))[0]):
            continue
        _chave = curadoria.norm(_texto(q.statement))  # S-544
        if _chave and _chave in _vistas:
            continue  # S-424: ativa/gemea ja contada vence a concluida
        if not _respondivel(q):
            if not (_chave and _chave in _vistas_invalidas):
                excluidas_invalidas += 1  # S-186: mesmo filtro da fila
                if _chave:
                    _vistas_invalidas.add(_chave)
            continue
        if _chave:
            _vistas.add(_chave)
        concluidas += 1
    return {
        "vencidas": len(vencidas),
        "total_fila": len(vencidas) + len(proximas),
        "concluidas": concluidas,
        "excluidas_invalidas": excluidas_invalidas,
        "proxima": proximas[0]["vencimento"] if proximas else None,
        "questoes": vencidas,
        "proximas": proximas[:20],
        "intervalos_dias": INTERVALOS,
    }


def estatisticas_assuntos(db: Session, dono: str, fonte: str = "",
                          nivel: str = "", preset: str | None = None) -> dict:
    """Desempenho por disciplina e assunto, do mais fraco para o mais forte.

    Assuntos com menos de MIN_TENTATIVAS_ASSUNTO tentativas vão para o fim
    marcados como "poucos dados" — 1 erro em 1 tentativa não é diagnóstico.
    Filtros opcionais por fonte (oficial_fcc/inedita/material_john) e nível
    (medio/superior) separam oficiais de inéditas sem perder a visão geral.
    """
    # S-595: is_correct pelo CAST (idem garantir_fila): "false"
    # contava acerto e a estatistica inflava p/ 100%.
    q = (db.query(cast(Attempt.is_correct, String),
                  cast(Attempt.created_at, String),  # S-793
                  Question,
                  cast(Question.needs_review, String),
                  cast(Question.arquivada, String))  # S-631
         # S-828: created_at da questao fora do load -- o da
         # tentativa ja vinha pelo CAST (S-793), mas a Question
         # inteira estourava no processor DateTime se o dela
         # fosse legado ilegivel/BLOB.
         .options(defer(Question.created_at))
         .join(Question, Question.id == Attempt.question_id)
         .filter(Attempt.owner_id == dono, Attempt.is_correct.isnot(None)))
    if fonte:
        _grupo = {"oficial": ("oficial", "oficial_fcc"),
                  "oficial_fcc": ("oficial", "oficial_fcc"),
                  "material": ("material", "material_john"),
                  "material_john": ("material", "material_john")}.get(fonte, (fonte,))
        q = q.filter(Question.fonte.in_(_grupo))
    if nivel:
        q = q.filter(Question.nivel == nivel)
    assuntos: dict[tuple[str, str], dict] = {}
    disciplinas: dict[str, dict] = {}
    for ok_bruto, criada_em, questao, curadoria_bruta, arquivada_bruta in q.all():
        ok = _bool_legado(ok_bruto)
        if ok is None:
            continue
        if _bool_legado(curadoria_bruta) is True \
                or _bool_legado(arquivada_bruta) is True:
            continue  # S-631: curadoria/arquivada afirmativa fora
        # S-009: agrupar pela disciplina efetiva (prefixo explicito),
        # senao questao contaminada conta na materia errada.
        subj_ef, top_ef = curadoria.corrigir_disciplina(
            _texto(questao.subject), _texto(questao.topic),
            _texto(questao.statement))  # S-544
        chave = (curadoria.disciplina_canonica(subj_ef),
                 curadoria.topico_canonico(subj_ef, top_ef))
        a = assuntos.setdefault(chave, {"subject": chave[0], "topic": chave[1],
                                        "attempts": 0, "correct": 0, "wrong": 0,
                                        "last_at": None, "question_ids": set()})
        d = disciplinas.setdefault(chave[0], {"subject": chave[0], "attempts": 0,
                                              "correct": 0, "wrong": 0, "last_at": None})
        for alvo in (a, d):
            alvo["attempts"] += 1
            alvo["correct"] += 1 if ok else 0
            alvo["wrong"] += 0 if ok else 1
            # S-793: created_at pelo CAST + _data_legada (padrao
            # S-768): texto ilegivel nao estoura no processor
            # DateTime do ORM; a tentativa conta, so fica sem
            # last_at. Data parseavel em texto/BLOB vale a data.
            quando = _data_legada(criada_em)
            if quando and (alvo["last_at"] is None or quando > alvo["last_at"]):
                alvo["last_at"] = quando
        a["question_ids"].add(questao.id)

    def fechar(item: dict) -> dict:
        total = item["attempts"]
        return {**{k: v for k, v in item.items() if k not in ("last_at", "question_ids")},
                "accuracy": round(item["correct"] / total * 100) if total else 0,
                "last_at": item["last_at"].isoformat() if item["last_at"] else None,
                "poucos_dados": total < MIN_TENTATIVAS_ASSUNTO,
                **({"question_ids": sorted(item["question_ids"])} if "question_ids" in item else {})}

    # total geral (tentativas) NÃO zera sem decisão do dono; só a
    # listagem por disciplina/assunto esconde o fora-do-edital no DPE-PB
    total_geral = sum(d["attempts"] for d in disciplinas.values())
    acertos_geral = sum(d["correct"] for d in disciplinas.values())
    if preset == "dpe-pb":
        assuntos = {k: v for k, v in assuntos.items()
                    if not curadoria.fora_do_edital_dpe(k[0])}
        disciplinas = {k: v for k, v in disciplinas.items()
                       if not curadoria.fora_do_edital_dpe(k)}
    lista_assuntos = [fechar(a) for a in assuntos.values()]
    # fracos primeiro; poucos dados por último; desempate por mais tentativas
    lista_assuntos.sort(key=lambda a: (a["poucos_dados"], a["accuracy"],
                                       -a["attempts"], a["subject"], a["topic"]))
    lista_disciplinas = [fechar(d) for d in disciplinas.values()]
    lista_disciplinas.sort(key=lambda d: (d["poucos_dados"], d["accuracy"], -d["attempts"]))
    total = total_geral
    acertos = acertos_geral
    return {"fonte": fonte, "nivel": nivel,
            "min_tentativas": MIN_TENTATIVAS_ASSUNTO,
            "attempts": total, "correct": acertos, "wrong": total - acertos,
            "accuracy": round(acertos / total * 100) if total else 0,
            "by_subject": lista_disciplinas, "by_topic": lista_assuntos}
