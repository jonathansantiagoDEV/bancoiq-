"""Sessões de estudo do cronômetro, gravadas no servidor.

Contrato para o frontend (todas as rotas aceitam Bearer da conta ou
?aluno=<id do aparelho>, como o resto do progresso):

- POST /sessoes-estudo/iniciar
  body: {"client_id": "<id gerado no aparelho>", "tipo": "cronometro",
         "disciplina": "...", "topico": "...", "meta_segundos": 10800,
         "iniciado_em": "2026-12-15T22:00:00-03:00"}  (tudo opcional)
  -> sessão (201/200). Idempotente por client_id: repetir devolve a
     mesma sessão. Sem client_id, se já houver sessão em andamento do
     dono, devolve ela (retomada) em vez de abrir outra.
- POST /sessoes-estudo/{id}/encerrar
  body: {"pausas_segundos": 600, "encerrado_em": "<ISO com fuso>",
         "abandonada": false}  (tudo opcional)
  -> sessão encerrada com duracao_segundos calculada no servidor.
     Repetir o encerramento devolve a mesma sessão (idempotente).
- GET /sessoes-estudo/atual -> {"sessao": {...}|null, "decorrido_segundos": n}
- GET /sessoes-estudo/resumo?tz_offset_minutos=-180
  -> minutos de hoje/semana/total somando só sessões encerradas
     (a sessão em andamento entra em "em_andamento_segundos").
- GET /sessoes-estudo/historico?limite=30 -> {"sessoes": [...]}

Datas: o servidor guarda UTC ingênuo (padrão do projeto) e devolve ISO
com sufixo "Z". iniciado_em/encerrado_em do cliente só são aceitos com
fuso explícito e dentro de uma janela sã (até 12h atrás / 5min à
frente); fora disso vale o relógio do servidor. Duração máxima aceita:
12h por sessão (acima disso é cronômetro esquecido, não estudo).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import SessaoEstudo
from . import curadoria

DURACAO_MAX_SEGUNDOS = 12 * 60 * 60
TIPOS = ("cronometro", "bloco", "livre")


def _sem_tz(valor: datetime | None) -> datetime | None:
    # S-432: Postgres timestamptz volta aware; o relogio interno e
    # naive UTC (classe S-387/S-428). Normaliza p/ naive UTC antes
    # de comparar/subtrair, senao TypeError derruba o cronometro.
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


def _segundos_legado(valor) -> int | None:
    """S-521: segundos legados fora de tipo (texto "NaN"/"abc",
    NaN/Infinity float de coluna antiga sem tipo forte) derrubavam
    sessao_out/resumo com TypeError ou viravam o teto de 12h pelo
    min/max cru (NaN) e meta Infinity saia no JSON. Texto numerico
    vale como numero (padrao S-509/S-510); lixo vale None (sem
    duracao provavel), nunca numero inventado."""
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        return int(valor) if valor == valor \
            and abs(valor) != float("inf") else None
    if isinstance(valor, str):
        texto = valor.strip()
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        if digitos.isascii() and digitos.isdigit() and len(digitos) <= 18:
            return int(texto)
    return None


def _texto_legado(valor) -> str:
    """S-546: texto gravado como esta; nao-texto (BLOB/int) vale
    vazio, nunca derruba atual/historico no JSON (classe S-510)."""
    return valor if isinstance(valor, str) else ""


def _status_legado(valor) -> str:
    """S-571: status gravado com caixa/espaco (" Em_Andamento ")
    normaliza, igual ao bloco do simulado (S-545); nao-texto vale
    vazio. Sem isto a aberta sumia do atual/resumo e o encerrar
    nao fechava."""
    return valor.strip().lower() if isinstance(valor, str) else ""


def _status_e(status: str):
    """Filtro SQL do status normalizado (caixa/espaco das pontas),
    para a busca achar a linha legada sem varrer o dono inteiro."""
    return func.lower(func.trim(SessaoEstudo.status)) == status


def _iso(dt: datetime | None) -> str | None:
    dt = _sem_tz(dt)  # S-432: aware nao sai "+00:00Z"
    return dt.isoformat() + "Z" if dt else None


def _parse_cliente(valor: str | None, agora: datetime) -> datetime | None:
    """ISO do cliente -> UTC ingênuo, só com fuso e janela sã."""
    if not valor:
        return None
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None  # sem fuso não dá para saber o instante real
        # S-432: extremo do calendario ("9999-12-31T23:59:59-03:00")
        # passa no fromisoformat e estoura OverflowError aqui; fora
        # da janela sa vale o servidor, como ISO invalido.
        utc = dt.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return None
    agora = _sem_tz(agora)
    if utc > agora + timedelta(minutes=5) or utc < agora - timedelta(hours=12):
        return None
    return utc


def sessao_out(s: SessaoEstudo, agora: datetime | None = None) -> dict:
    agora = _agora(agora)
    decorrido = None
    iniciado = _sem_tz(s.iniciado_em)  # S-432
    pausas = _segundos_legado(s.pausas_segundos) or 0  # S-521
    if _status_legado(s.status) == "em_andamento" and iniciado:  # S-571
        decorrido = max(0, min(DURACAO_MAX_SEGUNDOS,
                               int((agora - iniciado).total_seconds())
                               - pausas))
    duracao = _segundos_legado(s.duracao_segundos)  # S-521
    meta = _segundos_legado(s.meta_segundos)  # S-521
    return {
        # S-546: apoio nao-texto degrada so ele (vazio/None/padrao)
        "id": s.id,
        "client_id": s.client_id if isinstance(s.client_id, str)
        else None,
        "tipo": _texto_legado(s.tipo) or "cronometro",
        "disciplina": _texto_legado(s.disciplina),
        "topico": _texto_legado(s.topico),
        "status": _status_legado(s.status),  # S-571
        "iniciado_em": _iso(s.iniciado_em),
        "encerrado_em": _iso(s.encerrado_em),
        "pausas_segundos": max(0, min(DURACAO_MAX_SEGUNDOS, pausas)),
        # S-287: duracao legada fora de 0..12h nao vaza p/ a tela
        "duracao_segundos": (max(0, min(DURACAO_MAX_SEGUNDOS, duracao))
                             if duracao is not None else None),
        "decorrido_segundos": decorrido,
        "meta_segundos": (max(0, min(DURACAO_MAX_SEGUNDOS, meta))
                          if meta is not None else None),
    }


def atual(db: Session, dono: str) -> SessaoEstudo | None:
    return (db.query(SessaoEstudo)
            .filter(SessaoEstudo.owner_id == dono,
                    _status_e("em_andamento"))  # S-571
            .order_by(SessaoEstudo.id.desc()).first())


def iniciar(db: Session, dono: str, client_id: str = "", tipo: str = "",
            disciplina: str = "", topico: str = "",
            meta_segundos: int | None = None, iniciado_em: str = "",
            agora: datetime | None = None,
            autorizar_nova=None) -> tuple[SessaoEstudo, bool]:
    """Abre (ou retoma) a sessão. Retorna (sessão, retomada)."""
    agora = _agora(agora)
    client_id = (client_id or "").strip()
    if len(client_id) > 64:
        # S-303: truncar em 64 fazia ids longos distintos com o mesmo
        # prefixo colidirem na mesma sessao (a nova nunca abria).
        # Hash mantem a coluna de 64 e a idempotencia do reenvio.
        import hashlib
        client_id = hashlib.sha256(client_id.encode()).hexdigest()
    if client_id:
        existente = (db.query(SessaoEstudo)
                     .filter_by(owner_id=dono, client_id=client_id).first())
        if existente is not None:
            return existente, True
    else:
        aberta = atual(db, dono)
        if aberta is not None:
            return aberta, True
    # S-026: cota so para sessao que vai gravar de verdade
    # (retomada acima nao queima). O callback levanta se estourou.
    if autorizar_nova is not None:
        autorizar_nova()
    # S-167 (L18): uma sessao aberta por dono. client_id novo com outra
    # aberta (app fechado sem encerrar, outro aparelho) abandonava a
    # antiga orfa em_andamento para sempre; agora ela fecha como
    # abandonada (nao soma no resumo) e a nova e a unica aberta.
    for orfa in (db.query(SessaoEstudo)
                 .filter(SessaoEstudo.owner_id == dono,
                         _status_e("em_andamento")).all()):  # S-571
        orfa.status = "abandonada"
        orfa.encerrado_em = agora
        iniciado_orfa = _sem_tz(orfa.iniciado_em)  # S-432
        if iniciado_orfa:
            bruto = int((agora - iniciado_orfa).total_seconds())
            orfa.duracao_segundos = max(
                0, min(DURACAO_MAX_SEGUNDOS,
                       bruto - (_segundos_legado(orfa.pausas_segundos)
                                or 0)))  # S-521
        orfa.atualizado_em = agora
    sessao = SessaoEstudo(
        owner_id=dono, client_id=client_id or None,
        tipo=tipo if tipo in TIPOS else "cronometro",
        disciplina=curadoria.disciplina_canonica(disciplina)[:120]
        if disciplina else "",
        topico=curadoria.topico_canonico(disciplina, topico)[:160]
        if topico else "",
        status="em_andamento",
        iniciado_em=_parse_cliente(iniciado_em, agora) or agora,
        meta_segundos=(max(0, min(int(meta_segundos), DURACAO_MAX_SEGUNDOS))
                       if meta_segundos else None),
        criado_em=agora, atualizado_em=agora)
    db.add(sessao)
    db.commit()
    db.refresh(sessao)
    return sessao, False


def encerrar(db: Session, dono: str, sessao_id: int,
             pausas_segundos: int = 0, encerrado_em: str = "",
             abandonada: bool = False,
             agora: datetime | None = None) -> SessaoEstudo | None:
    """Encerra e calcula a duração no servidor. Idempotente."""
    agora = _agora(agora)
    sessao = (db.query(SessaoEstudo)
              .filter_by(id=sessao_id, owner_id=dono).first())
    if sessao is None:
        return None
    if _status_legado(sessao.status) != "em_andamento":  # S-571
        return sessao
    fim = _parse_cliente(encerrado_em, agora) or agora
    # S-432: iniciado aware normaliza; NULL legado = sem largada
    # conhecida, duracao 0 (nao derruba o encerramento)
    iniciado = _sem_tz(sessao.iniciado_em)
    if iniciado is None:
        bruto = 0
    else:
        if fim < iniciado:
            fim = agora
        bruto = max(0, int((fim - iniciado).total_seconds()))
    pausas = max(0, min(int(pausas_segundos or 0), bruto))
    sessao.pausas_segundos = pausas
    sessao.encerrado_em = fim
    sessao.duracao_segundos = max(0, min(DURACAO_MAX_SEGUNDOS, bruto - pausas))
    sessao.status = "abandonada" if abandonada else "encerrada"
    sessao.atualizado_em = agora
    db.commit()
    db.refresh(sessao)
    return sessao


def historico(db: Session, dono: str, limite: int = 30) -> list[dict]:
    linhas = (db.query(SessaoEstudo)
              .filter(SessaoEstudo.owner_id == dono)
              .order_by(SessaoEstudo.iniciado_em.desc(), SessaoEstudo.id.desc())
              .limit(max(1, min(limite, 200))).all())
    return [sessao_out(s) for s in linhas]


def resumo(db: Session, dono: str, tz_offset_minutos: int = -180,
           agora: datetime | None = None) -> dict:
    """Totais honestos: só sessão encerrada soma; a aberta vai à parte.
    tz_offset_minutos é o fuso do aluno (ex.: -180 = America/Fortaleza)
    para 'hoje' ser o dia dele, não o dia UTC do servidor."""
    agora = _agora(agora)
    offset = timedelta(minutes=max(-720, min(int(tz_offset_minutos or 0), 840)))
    hoje_local = (agora + offset).date()
    inicio_semana_local = hoje_local - timedelta(days=hoje_local.weekday())
    encerradas = (db.query(SessaoEstudo)
                  .filter(SessaoEstudo.owner_id == dono,
                          _status_e("encerrada")).all())  # S-571
    hoje_seg = semana_seg = total_seg = 0
    # S-167 (L18): sessao com iniciado_em no futuro (relogio/dado
    # legado) nao soma em hoje/semana/total nem na contagem.
    encerradas = [s for s in encerradas
                  if not _sem_tz(s.iniciado_em)  # S-432: aware/NULL
                  or _sem_tz(s.iniciado_em) <= agora + timedelta(minutes=5)]
    for s in encerradas:
        # S-287: legado sem clamp (negativo/>12h) inflava o resumo
        # S-521: idem fora de tipo (texto/NaN vale 0 na soma)
        dur = max(0, min(DURACAO_MAX_SEGUNDOS,
                         _segundos_legado(s.duracao_segundos) or 0))
        total_seg += dur
        iniciado = _sem_tz(s.iniciado_em)
        if iniciado:
            try:
                dia_local = (iniciado + offset).date()
            except OverflowError:
                # S-558: iniciado legado no inicio do calendario
                # (0001-01-01) + offset negativo estoura; conta no
                # total, nunca em hoje/semana nem derruba o resumo.
                dia_local = None
            if dia_local == hoje_local:
                hoje_seg += dur
            if dia_local is not None and dia_local >= inicio_semana_local:
                semana_seg += dur
    aberta = atual(db, dono)
    return {
        "minutos_hoje": round(hoje_seg / 60),
        "minutos_semana": round(semana_seg / 60),
        "minutos_total": round(total_seg / 60),
        "segundos_hoje": hoje_seg, "segundos_semana": semana_seg,
        "segundos_total": total_seg,
        "sessoes_encerradas": len(encerradas),
        "em_andamento": sessao_out(aberta, agora) if aberta else None,
    }
