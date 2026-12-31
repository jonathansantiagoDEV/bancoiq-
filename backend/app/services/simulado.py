"""Simulado estilo prova da DPE-PB, Técnico da Defensoria (FCC) — Fase 4.

Formato do edital: 60 questões, 3 horas, sem redação.
- 20 de Conhecimentos Gerais, peso 1 (máx. 20 pontos)
- 40 de Conhecimentos Específicos, peso 2 (máx. 80 pontos)
- Nota máxima ponderada: 100.

A distribuição por disciplina dentro de cada bloco é uma APROXIMAÇÃO
razoável do edital (a FCC não garante réplica): Gerais puxa Português;
Específicos puxa Constitucional/Administrativo e cobre todos os grupos
vulneráveis. Se uma disciplina não tiver questões suficientes no acervo,
completa com outras do MESMO bloco e a composição real fica registrada e
mostrada no resultado — nunca trava nem inventa questão. Questão sem
gabarito ou em curadoria nunca entra.

Prioridade de montagem: questão que o aluno ainda NÃO respondeu vem
antes da já respondida (simulado repetido com questão decorada infla a
nota e perde o valor de termômetro); dentro de cada grupo, oficial FCC
primeiro, depois inédita, depois material/sem etiqueta. No primeiro
simulado, com oficiais ainda não respondidas, a prova sai quase toda
oficial. Sem repetida dentro do mesmo simulado.

Durante a prova o gabarito NÃO vai para a tela (sem correct_option nem
comentário) e não há feedback de acerto — diferente do treino. As
respostas são salvas no servidor a cada marcação: sair e voltar retoma
onde parou, com o relógio correndo pelo prazo gravado (prova de verdade
não pausa). Ao entregar (ou ao zerar o tempo, na próxima visita/chamada),
cada questão vira UMA tentativa no histórico — branco conta como erro —
e alimenta estatísticas e revisão espaçada como o treino, sem duplicar:
entregar de novo devolve o mesmo resultado sem gerar tentativa nova.
Abandonar (com confirmação na tela) não registra tentativa nenhuma.

Legado: simulado iniciado no formato anterior (70 questões / 3h30)
termina como começou — prazo, composição e nota máxima gravados são
respeitados; só simulado NOVO nasce em 60 questões / 3h.
"""
import hashlib
import json
import random
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, cast, func
from sqlalchemy.orm import Session, defer

from ..models import Attempt, Question, Simulado, SimuladoQuestao
from . import curadoria, revisao as revisao_svc

DURACAO_PADRAO = 3 * 60 * 60  # 3 horas, como no edital (simulado NOVO)
# Simulado antigo já em andamento no formato anterior (70 questões /
# 3h30) NÃO é cortado no meio: ele termina com o prazo e a composição
# gravados. O teto legado só existe para prazo absurdo (ex.: o bug das
# 6h) não virar prova infinita — nunca para encurtar prova em curso.
DURACAO_LEGADO_MAX = 3 * 60 * 60 + 30 * 60  # 3h30, formato anterior

# Cotas por disciplina (aproximação do edital — ver docstring).
COTAS = {
    "gerais": {
        "Língua Portuguesa": 10,
        "Legislação da Defensoria": 6,
        "Conhecimentos Jurídicos e Institucionais": 4,
    },
    "especificos": {
        "Administração Pública Aplicada às Defensorias": 6,
        "Direito do Consumidor": 4,
        "Direito Constitucional": 7,
        "Direito Administrativo": 7,
        "Direitos Humanos": 4,
        "Direito da Criança e do Adolescente": 3,
        "Direito do Idoso": 2,
        "Direito da Pessoa com Deficiência": 3,
        "Direito da Mulher": 2,
        "Direito da Pessoa em Situação de Rua": 2,
    },
}
PESOS = {"gerais": 1, "especificos": 2}
TOTAIS = {"gerais": 20, "especificos": 40}
TOTAL_QUESTOES = sum(TOTAIS.values())  # 60, como no edital
assert all(sum(c.values()) == TOTAIS[b] for b, c in COTAS.items())
ROTULOS = {"gerais": "Conhecimentos Gerais", "especificos": "Conhecimentos Específicos"}
_FONTE_PRIORIDADE = {"oficial_fcc": 0, "inedita": 1, "material_john": 2, "": 3}


def _sem_tz(valor: datetime | None) -> datetime | None:
    # S-430: Postgres timestamptz volta aware; o relogio interno e
    # naive UTC (classe S-387/S-428). Normaliza p/ naive UTC antes
    # de comparar/subtrair, senao TypeError derruba a prova.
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


def _status_legado(valor) -> str:
    """S-580: status gravado com caixa/espaco (" Em_Andamento ")
    normaliza, igual ao status da sessao (S-571); nao-texto vale
    vazio. Sem isto a prova aberta sumia do atual e a entregue
    nao revelava nem era idempotente."""
    return valor.strip().lower() if isinstance(valor, str) else ""


def _status_e(status: str):
    """Filtro SQL do status normalizado (caixa/espaco das pontas)."""
    return func.lower(func.trim(Simulado.status)) == status


def _texto(valor) -> str:
    """S-522: campo nao-texto legado (BLOB/int) vale vazio, nunca
    derruba montar/detalhe/entrega com TypeError/AttributeError
    (mesma classe do S-510 no pacote offline)."""
    return valor if isinstance(valor, str) else ""


def _ano_legado(valor) -> int | None:
    """S-522: year gravado como texto/lixo legado vira None na
    leitura (sem inventar ano), como no pacote offline (S-510)."""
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


def _iso_z(dt: datetime | None) -> str | None:
    """ISO com sufixo Z: o banco guarda UTC ingênuo e, sem o Z, o
    navegador lia o prazo como hora local (UTC-3) e o cronômetro de 3h
    abria com 6h. Este era o bug das '6 horas'."""
    dt = _sem_tz(dt)  # S-430: aware nao sai "+00:00Z"
    return dt.isoformat() + "Z" if dt else None


def _duracao_legado(valor) -> int | None:
    """S-533: duracao_segundos fora de tipo (texto "abc"/"10800",
    NaN float, fracionaria) derrubava resumo/reparo na comparacao
    crua com 0 e no timedelta. Texto numerico vale como numero
    (padrao S-509/S-521); lixo/NaN/bool vale None (sem duracao
    provavel), nunca numero inventado."""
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


def _contagem_legado(valor) -> int | None:
    """S-557: nota/acertos/total legados fora de tipo (texto lixo,
    BLOB, negativo) saiam crus no resumo/detalhe/historico e o
    BLOB derrubava o JSON. Texto numerico vale como numero
    (padrao S-533); lixo/negativo vale None, sem inventar nota."""
    numero = _duracao_legado(valor)
    return numero if numero is not None and numero >= 0 else None


def _tempo_usado_legado(simulado: Simulado) -> int | None:
    """S-557: tempo_usado legado fora de tipo/negativo/acima da
    duracao saia cru na leitura; lixo vale None, numero clampado
    em 0..duracao efetiva (a entrega ja capa assim)."""
    numero = _duracao_legado(simulado.tempo_usado_segundos)
    if numero is None:
        return None
    return max(0, min(duracao_efetiva(simulado), numero))


def _bloco_legado(valor) -> str | None:
    """S-545: bloco gravado com caixa/espaco (" Gerais ") derrubava
    a entrega com KeyError em acertos[bloco]. Normaliza caixa/
    espaco; desconhecido/nao-texto vale None (sem inventar bloco),
    a tentativa registra igual e so nao soma em bloco nenhum."""
    bloco = valor.strip().lower() if isinstance(valor, str) else ""
    return bloco if bloco in PESOS else None


def _resposta_legado(valor) -> str | None:
    """S-569: resposta gravada vale a letra A-E normalizada ou
    None (branco/sem resposta legivel), igual a entrega (S-545);
    BLOB/lixo cru derrubava o detalhe no JSON."""
    letra = _texto(valor).strip().upper()
    return letra if letra in tuple("ABCDE") else None


def _marcada_legado(valor) -> bool:
    """S-569: marcada_revisar legada em texto ("false" de coluna
    antiga) contava como marcada pelo bool() cru; so afirmativo
    explicito marca, lixo vale False."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return valor == 1
    return isinstance(valor, str) and valor.strip().lower() in (
        "true", "1", "sim")


def _marcada_item(item: SimuladoQuestao) -> bool:
    """S-677: marcada gravada "false" em texto lia True no ORM
    antes do _marcada_legado ver o valor; a leitura e pelo CAST
    guardado em _itens (padrao S-617). Item fora de _itens vale
    o atributo."""
    return _marcada_legado(getattr(item, "_marcada_bruto",
                                   item.marcada_revisar))


def _acertou_legado(item: SimuladoQuestao) -> bool | None:
    """S-617: acertou legado em texto ("false" de coluna antiga)
    lido pelo ORM vira True sempre (bool("false")) e o cru do
    detalhe/resultado contava erro como acerto. A leitura e pelo
    CAST p/ texto guardado em _itens (padrao S-595/S-606):
    afirmativo vale True, negativo vale False, resto (2, lixo,
    NULL) vale None — invalida, fora dos totais/erros (S-263),
    sem inventar acerto. Item fora de _itens vale o atributo."""
    bruto = getattr(item, "_acertou_bruto", item.acertou)
    if isinstance(bruto, bool):
        return bruto
    if isinstance(bruto, (int, float)):
        return True if bruto == 1 else False if bruto == 0 else None
    if isinstance(bruto, str):
        texto = bruto.strip().lower()
        if texto in ("true", "1", "sim"):
            return True
        if texto in ("false", "0", "nao", "não"):
            return False
    return None


def _tempo_esgotado_legado(db: Session, simulado: Simulado) -> bool:
    """S-606: tempo_esgotado legado em texto ("false") lido pelo
    ORM vira True sempre (bool("false")) e o bool() cru do
    resumo/resultado mostrava prova entregue no prazo como
    esgotada. Leitura pelo CAST p/ texto (padrao S-595) +
    afirmativo explicito; lixo vale False, sem inventar
    esgotamento. Sem id (nao gravado), vale o atributo cru."""
    if simulado.id is not None:
        bruto = (db.query(cast(Simulado.tempo_esgotado, String))
                 .filter(Simulado.id == simulado.id).scalar())
        return _marcada_legado(bruto)
    return _marcada_legado(simulado.tempo_esgotado)


def _peso_legado(item: SimuladoQuestao) -> int | None:
    """S-569: peso fora de tipo/nao-positivo vale o peso do bloco
    (mesma regra da entrega, S-545); bloco desconhecido vale None,
    sem inventar peso."""
    numero = _duracao_legado(item.peso)
    if numero and numero > 0:
        return numero
    bloco = _bloco_legado(item.bloco)
    return PESOS[bloco] if bloco is not None else None


def duracao_efetiva(simulado: Simulado) -> int:
    """Duração gravada da prova, com teto legado: simulado novo nasce
    com 3h (criar limita), antigo em andamento mantém os 3h30 dele, e
    duração absurda (bug das 6h) é aparada em 3h30 — nunca abaixo do
    que a prova em curso prometeu."""
    # S-477: negativa legada passava (o ``or`` so cobre 0/NULL):
    # duracao negativa, prazo antes da largada e tempo usado
    # negativo na entrega. Nao-positiva vale o padrao, como 0.
    # S-533: idem fora de tipo, via _duracao_legado.
    gravada = _duracao_legado(simulado.duracao_segundos)
    if not gravada or gravada < 0:
        gravada = DURACAO_PADRAO
    return min(gravada, DURACAO_LEGADO_MAX)


def prazo_efetivo(simulado: Simulado) -> datetime | None:
    """Prazo real da prova: nunca além de iniciado + duração gravada
    (3h no formato atual; 3h30 no legado em andamento)."""
    prazo = _sem_tz(simulado.prazo_em)  # S-430
    if not prazo:
        return None
    iniciado = _sem_tz(simulado.iniciado_em)
    # S-792: duracao legada 0/NULL/texto vazio vale o padrao em
    # duracao_efetiva (S-477/S-533) -- exigir truthy aqui deixava
    # prazo gravado absurdo (+10h) sem teto e a prova nao auto-
    # entregava no fim das 3h.
    if iniciado:
        try:
            teto = iniciado + timedelta(seconds=duracao_efetiva(simulado))
        except OverflowError:
            # S-463: iniciado extremo (9999-12-31 legado) + duracao
            # passa do calendario; teto que nao cabe vale o prazo
            # gravado, nunca 500 no detalhe/historico.
            return prazo
        return min(prazo, teto)
    return prazo


def _datas_carregadas(simulado: Simulado) -> dict:
    """S-841: datas ja parseadas na leitura (S-831/S-841), p/
    restaurar apos commit: expire/refresh recarregaria a coluna
    legada ilegivel/BLOB e estouraria no processor DateTime."""
    return {campo: simulado.__dict__[campo]
            for campo in ("iniciado_em", "prazo_em", "entregue_em")
            if campo in simulado.__dict__}


def _restaurar_datas(simulado: Simulado, datas: dict) -> None:
    # S-841: set_committed_value limpa o expire sem marcar dirty
    # (o gravado legado nao e reescrito no proximo commit).
    from sqlalchemy.orm.attributes import set_committed_value
    for campo, valor in datas.items():
        set_committed_value(simulado, campo, valor)


def reparar_prazo(db: Session, simulado: Simulado) -> Simulado:
    """Persiste o prazo corrigido só se o gravado passar do teto legado
    (3h30 da largada). Prova antiga de 3h30 em andamento fica intacta."""
    efetivo = prazo_efetivo(simulado)
    # S-430: comparar na mesma base (aware gravado x efetivo naive)
    if efetivo and simulado.prazo_em \
            and efetivo < _sem_tz(simulado.prazo_em):
        simulado.prazo_em = efetivo
        # S-533: comparacao crua com texto legado derrubava o reparo
        if (_duracao_legado(simulado.duracao_segundos) or 0) \
                > DURACAO_LEGADO_MAX:
            simulado.duracao_segundos = DURACAO_LEGADO_MAX
        _datas = _datas_carregadas(simulado)  # S-841
        _datas["prazo_em"] = efetivo
        db.commit()
        _restaurar_datas(simulado, _datas)
    return simulado


def do_dono(db: Session, simulado_id: int,
            dono: str) -> Simulado | None:
    """S-852: simulado por id do dono (GET/responder/entregar/
    abandonar) com as datas pelo CAST + defer (padrao S-831/
    S-841) -- a rota carregava o Simulado inteiro e data legada
    ilegivel/BLOB respondia 500 nas quatro, inclusive abandonar.
    Data legivel vale a data; ilegivel vale None, sem inventar
    nem reescrever o gravado. None = nao existe p/ este dono."""
    linha = (db.query(Simulado,
                      cast(Simulado.iniciado_em, String),
                      cast(Simulado.prazo_em, String),
                      cast(Simulado.entregue_em, String))
             .options(defer(Simulado.iniciado_em),
                      defer(Simulado.prazo_em),
                      defer(Simulado.entregue_em))
             .filter(Simulado.id == simulado_id,
                     Simulado.owner_id == dono).first())
    if linha is None:
        return None
    simulado, iniciado, prazo, entregue = linha
    simulado.__dict__["iniciado_em"] = revisao_svc._data_legada(iniciado)
    simulado.__dict__["prazo_em"] = revisao_svc._data_legada(prazo)
    simulado.__dict__["entregue_em"] = revisao_svc._data_legada(entregue)
    return reparar_prazo(db, simulado)


# ---------------------------------------------- texto-base compartilhado
# Questão oficial de Português costuma vir com a instrução da prova
# original ("Para responder às questões de números 13 a 16, considere o
# texto abaixo.") + o texto embutido no enunciado. No simulado a
# numeração é outra: a instrução vira "considere o texto abaixo para
# responder a esta questão", o texto-base vai separado (campo contexto)
# e questões do mesmo texto ficam juntas na ordem da prova. Se a
# instrução existe mas o texto-base NÃO veio junto (contexto órfão:
# só a ordem e o comando, sem o texto), a questão fica fora do
# simulado — responder sem o texto seria chute, não treino.
_INSTRUCAO_CONTEXTO = re.compile(
    r"^\s*(?:aten[cç][aã]o\s*[:\-–—]?\s*)?"
    r"(?:para responder [aà]s quest[õo]es[^.]{0,80}\.|"
    r"considere o texto abaixo[^.]{0,80}\.|"
    r"leia o texto[^.]{0,80}\.|"
    r"baseie-se no texto abaixo[^.]{0,80}\.)\s*",
    re.IGNORECASE)
_REF_FAIXA = re.compile(
    r"quest[õo]es\s+(?:de\s+n[úu]meros\s+)?\d+\s*(?:a|e|-|–)\s*\d+",
    re.IGNORECASE)


def separar_contexto(statement: str) -> tuple[str, str, bool]:
    """(contexto, enunciado, orfao). Sem instrução de texto-base,
    contexto vazio e enunciado = statement original."""
    texto = _texto(statement).strip()  # S-522
    m = _INSTRUCAO_CONTEXTO.match(texto)
    if not m:
        return "", texto, False
    resto = texto[m.end():].strip()
    # texto-base embutido é longo; só o comando (curto) = órfão
    if len(resto) < 350:
        return "", texto, True
    partes = [p.strip() for p in re.split(r"\n\s*\n", resto) if p.strip()]
    if len(partes) >= 2 and len(partes[-1]) <= 700 \
            and len("\n\n".join(partes[:-1])) >= 300:
        return "\n\n".join(partes[:-1]), partes[-1], False
    return resto, "", False


def contexto_orfao(statement: str) -> bool:
    return separar_contexto(statement)[2]


def _chave_contexto(statement: str) -> str:
    contexto, _, _ = separar_contexto(statement)
    if not contexto:
        return ""
    return hashlib.sha256(
        curadoria.norm(contexto)[:400].encode("utf-8")).hexdigest()[:16]


def _agrupar_contextos(escolhidas: list[tuple[Question, str]]
                       ) -> list[tuple[Question, str]]:
    """Questões do mesmo texto-base ficam consecutivas dentro do bloco,
    na posição da primeira delas (como na prova original)."""
    saida: list[tuple[Question, str]] = []
    posicao_grupo: dict[tuple[str, str], int] = {}
    for q, bloco in escolhidas:
        chave = _chave_contexto(q.statement)
        grupo = (bloco, chave)
        if chave and grupo in posicao_grupo:
            saida.insert(posicao_grupo[grupo] + 1, (q, bloco))
            for g in posicao_grupo:
                if posicao_grupo[g] > posicao_grupo[grupo]:
                    posicao_grupo[g] += 1
            posicao_grupo[grupo] += 1
        else:
            if chave:
                posicao_grupo[grupo] = len(saida)
            saida.append((q, bloco))
    return saida


def _disciplina_efetiva(q: Question) -> str | None:
    """S-116 (M12): disciplina que manda e a efetiva (prefixo do
    enunciado via corrigir_disciplina), igual as outras telas."""
    return curadoria.disciplina_canonica(
        curadoria.corrigir_disciplina(
            _texto(q.subject), _texto(q.topic), _texto(q.statement))[0])


def _questao_respondivel(q: Question) -> bool:
    """S-182: so entra questao que da para responder e acertar:
    enunciado com texto, gabarito em A-E maiusculo (a resposta
    gravada e maiuscula; "a"/"F"/" " nunca iguala) e a
    alternativa do gabarito com texto. Legada/importada fora
    disso era erro garantido na prova."""
    if not _texto(q.statement).strip():  # S-522
        return False
    gab = _texto(q.correct_option)
    if gab not in ("A", "B", "C", "D", "E"):
        return False
    return bool(_texto(getattr(q, f"option_{gab.lower()}", "")).strip())


def _gabarito_respondivel(q: Question) -> str | None:
    """S-187: gabarito utilizavel ou None (enunciado com texto,
    gabarito em A-E com minuscula normalizada, alternativa do
    gabarito com texto). montar() exclui a invalida (S-182),
    mas simulado legado/gabarito editado depois chegava na
    entrega: "a" nunca igualava "A" e invalida virava erro
    garantido na estatistica/revisao (classe do S-183)."""
    if not _texto(q.statement).strip():  # S-522
        return None
    gab = _texto(q.correct_option).strip().upper()
    if gab not in tuple("ABCDE"):
        return None
    if not _texto(getattr(q, f"option_{gab.lower()}", "")).strip():
        return None
    return gab


def _ordenar_pool(questoes: list[Question], respondidas: set[int],
                  rng: random.Random) -> list[Question]:
    """Não respondida antes; dentro do grupo, oficial primeiro. Sorteio
    dentro de cada faixa."""
    embaralhadas = list(questoes)
    rng.shuffle(embaralhadas)
    return sorted(embaralhadas,
                  key=lambda q: (1 if q.id in respondidas else 0,
                                 _FONTE_PRIORIDADE.get(_texto(q.fonte), 3)))


def montar(db: Session, dono: str, owner_acervo: str,
           rng: random.Random | None = None,
           formato: str = "dpe-pb") -> tuple[list[tuple[Question, str]], dict]:
    """Escolhe as 60 questões (20/40) e devolve (questão, bloco) na ordem da
    prova + a composição real. Disciplina sem questões suficientes é
    completada com outras do mesmo bloco (registrado em 'completado_com')."""
    rng = rng or random.Random()
    generico = formato != "dpe-pb"
    cotas_local = COTAS
    totais_local = TOTAIS
    disciplinas = [d for bloco in COTAS.values() for d in bloco]
    # Sem filtro de disciplina no SQL: importações antigas gravaram
    # apelidos ("Português" x "Língua Portuguesa") e o agrupamento é
    # pela disciplina canônica — senão as oficiais de Português ficavam
    # fora do simulado. Contexto órfão (instrução sem texto-base) fora.
    # S-116 (M12): cota pela disciplina efetiva e so gabarito
    # verificado — antes era pela gravada e gabarito nao
    # verificado contava na nota.
    _efetiva = _disciplina_efetiva

    # S-631: flags em texto ('true'/'false') pelo CAST p/ texto:
    # needs_review/arquivada='true' nao casavam o isnot(True) e
    # questao em curadoria/arquivada era montada na prova;
    # answer_verified='true' nao casava o is_(True) e a
    # verificada sumia. So afirmativa explicita decide.
    pool_bruto = [q for q, curadoria_bruta, arquivada_bruta, verificada_bruta in (
            db.query(Question, cast(Question.needs_review, String),
                     cast(Question.arquivada, String),
                     cast(Question.answer_verified, String))
            # S-819: created_at legado ilegivel fora do load --
            # cru, derrubava montar/detalhe/entrega no processor
            # DateTime (padrao S-807).
            .options(defer(Question.created_at))
            .filter(Question.owner_id.in_(owner_acervo if isinstance(owner_acervo, (list, tuple)) else [owner_acervo]),
                    Question.correct_option.isnot(None))
            .all())
            if not _marcada_legado(curadoria_bruta)
            and not _marcada_legado(arquivada_bruta)
            and _marcada_legado(verificada_bruta)]
    if generico:
        # Ciclo 52: fora do preset DPE-PB o simulado nasce das
        # disciplinas do proprio banco do usuario, proporcional ao
        # que ele cadastrou -- sem cotas/disciplinas da DPE.
        from collections import Counter as _Counter
        contagem = _Counter(_efetiva(q) for q in pool_bruto
                            if _questao_respondivel(q)
                            and not contexto_orfao(q.statement)
                            and _efetiva(q) != curadoria.A_CLASSIFICAR)
        disciplinas = sorted(contagem)
        alvo = min(TOTAL_QUESTOES, sum(contagem.values()))
        cotas_g = {}
        if alvo and contagem:
            resto = alvo
            for d in disciplinas:
                cotas_g[d] = max(1, round(alvo * contagem[d] / sum(contagem.values()))) if resto > 0 else 0
                resto -= cotas_g[d]
            # ajusta arredondamento sem passar do disponivel
            while sum(cotas_g.values()) > alvo:
                d = max(cotas_g, key=lambda x: cotas_g[x])
                cotas_g[d] -= 1
            while sum(cotas_g.values()) < alvo:
                cand = [d for d in disciplinas if cotas_g[d] < contagem[d]]
                if not cand:
                    break
                d = max(cand, key=lambda x: contagem[x] - cotas_g[x])
                cotas_g[d] += 1
        cotas_local = {"gerais": cotas_g}
        totais_local = {"gerais": alvo}
    pool_filtrado = [q for q in pool_bruto
            if _efetiva(q) in disciplinas
            and _questao_respondivel(q)
            and not contexto_orfao(q.statement)]
    excluidas_invalidas = sum(
        1 for q in pool_bruto
        if _efetiva(q) in disciplinas and not _questao_respondivel(q))
    # Dedupe por enunciado normalizado: a mesma questão pode existir em
    # duas linhas (acervo pessoal + base compartilhada, ids diferentes)
    # e entrava duas vezes na mesma prova. Fica a de fonte prioritária
    # (oficial primeiro), desempate pelo menor id. Enunciado vazio não
    # deduplica (sem texto não dá para afirmar que é a mesma questão).
    pool = []
    enunciados_vistos: set[str] = set()
    duplicadas_removidas = 0
    for q in sorted(pool_filtrado,
                    key=lambda x: (_FONTE_PRIORIDADE.get(_texto(x.fonte), 3),
                                   x.id)):
        chave = curadoria.norm(q.statement)
        if chave and chave in enunciados_vistos:
            duplicadas_removidas += 1
            continue
        if chave:
            enunciados_vistos.add(chave)
        pool.append(q)
    excluidas_orfao = sum(1 for q in pool_bruto
                          if _efetiva(q) in disciplinas
                          and contexto_orfao(q.statement))
    respondidas = {qid for (qid,) in db.query(Attempt.question_id)
                   .filter(Attempt.owner_id == dono,
                           Attempt.is_correct.isnot(None)).distinct().all()}
    # S-262: o dedupe pode ter descartado justamente a copia respondida
    # (pessoal) e mantido outra (base oficial) — por question_id a
    # mantida contava como nova. "Respondida" propaga pela chave do
    # enunciado normalizado para todas as copias do pool.
    if respondidas:
        chave_por_id = {q.id: curadoria.norm(q.statement)
                        for q in pool_filtrado}
        chaves_respondidas = {chave_por_id[qid] for qid in respondidas
                              if chave_por_id.get(qid)}
        if chaves_respondidas:
            respondidas |= {qid for qid, chave in chave_por_id.items()
                            if chave in chaves_respondidas}
    por_disciplina: dict[str, list[Question]] = {d: [] for d in disciplinas}
    for q in pool:
        por_disciplina[_efetiva(q)].append(q)
    for d in disciplinas:
        por_disciplina[d] = _ordenar_pool(por_disciplina[d], respondidas, rng)

    escolhidas: list[tuple[Question, str]] = []
    usadas: set[int] = set()
    composicao: dict = {"blocos": {}, "fontes": {}, "nao_respondidas": 0}
    for bloco, cotas in cotas_local.items():
        falta = 0
        detalhe = {}
        selecionadas_bloco: list[Question] = []
        for disciplina, cota in cotas.items():
            pegas = [q for q in por_disciplina[disciplina] if q.id not in usadas][:cota]
            for q in pegas:
                usadas.add(q.id)
                selecionadas_bloco.append(q)
            detalhe[disciplina] = {"cota": cota, "montadas": len(pegas)}
            falta += cota - len(pegas)
        completado: dict[str, int] = {}
        if falta > 0:
            # completa com outras disciplinas do mesmo bloco, mesma prioridade
            resto = _ordenar_pool(
                [q for d in cotas for q in por_disciplina[d] if q.id not in usadas],
                respondidas, rng)
            for q in resto[:falta]:
                usadas.add(q.id)
                selecionadas_bloco.append(q)
                canonica = _efetiva(q)
                completado[canonica] = completado.get(canonica, 0) + 1
                detalhe[canonica]["montadas"] += 1
        for q in selecionadas_bloco:
            escolhidas.append((q, bloco))
            fonte = _texto(q.fonte) or "sem_etiqueta"  # S-522
            composicao["fontes"][fonte] = composicao["fontes"].get(fonte, 0) + 1
            if q.id not in respondidas:
                composicao["nao_respondidas"] += 1
        composicao["blocos"][bloco] = {
            "rotulo": ROTULOS.get(bloco, "Questões do seu banco"), "peso": PESOS.get(bloco, 1),
            "esperado": totais_local[bloco], "montadas": len(selecionadas_bloco),
            "disciplinas": detalhe, "completado_com": completado,
        }
    composicao["total"] = len(escolhidas)
    composicao["esperado"] = sum(totais_local.values())
    composicao["formato"] = "generico" if generico else "dpe-pb"
    composicao["excluidas_contexto_orfao"] = excluidas_orfao
    composicao["duplicadas_removidas"] = duplicadas_removidas
    composicao["excluidas_invalidas"] = excluidas_invalidas
    return _agrupar_contextos(escolhidas), composicao


def _questao_elegivel(q: Question) -> bool:
    """S-693: so pontua/revela o que montar aceitaria hoje --
    fora de Curadoria/arquivada e com gabarito verificado, pelas
    flags gravadas (CAST guardado em _itens; padrao S-631).
    Questao fora de _itens vale o atributo."""
    return (not _marcada_legado(getattr(q, "_curadoria_bruta",
                                        q.needs_review))
            and not _marcada_legado(getattr(q, "_arquivada_bruta",
                                            q.arquivada))
            and _marcada_legado(getattr(q, "_verificada_bruta",
                                        q.answer_verified)))


def _itens(db: Session, simulado: Simulado) -> list[tuple[SimuladoQuestao, Question]]:
    # S-617: acertou tambem pelo CAST p/ texto (o ORM ja leu
    # "false" como True); o bruto fica no item p/ _acertou_legado
    # decidir, sem reescrever a linha na leitura.
    linhas = (db.query(SimuladoQuestao, Question,
                       cast(SimuladoQuestao.acertou, String),
                       cast(SimuladoQuestao.marcada_revisar, String),
                       cast(Question.needs_review, String),
                       cast(Question.arquivada, String),
                       cast(Question.answer_verified, String))
              .options(defer(Question.created_at))  # S-819
              .join(Question, Question.id == SimuladoQuestao.question_id)
              .filter(SimuladoQuestao.simulado_id == simulado.id)
              .order_by(SimuladoQuestao.ordem.asc()).all())
    itens = []
    for (item, questao, acertou_bruto, marcada_bruta, curadoria_bruta,
         arquivada_bruta, verificada_bruta) in linhas:
        item._acertou_bruto = acertou_bruto
        item._marcada_bruto = marcada_bruta  # S-677: idem marcada
        questao._curadoria_bruta = curadoria_bruta  # S-693
        questao._arquivada_bruta = arquivada_bruta
        questao._verificada_bruta = verificada_bruta
        itens.append((item, questao))
    return itens


def _questao_out(item: SimuladoQuestao, q: Question, revelar: bool) -> dict:
    """Questão do simulado. Sem revelar: NADA de gabarito/comentário."""
    contexto, enunciado, _orfao = separar_contexto(q.statement)
    # statement continua completo (compatibilidade), mas sem a faixa de
    # números da prova original; contexto/enunciado vão separados para
    # a tela mostrar o texto-base agrupado, uma vez, acima do comando.
    statement = (f"Considere o texto abaixo para responder a esta questão.\n\n"
                 f"{contexto}" + (f"\n\n{enunciado}" if enunciado else "")
                 ) if contexto else _texto(q.statement)  # S-522
    out = {
        # S-569: item legado fora de tipo degrada so ele na leitura
        "ordem": _contagem_legado(item.ordem), "id": q.id,
        "bloco": _bloco_legado(item.bloco) or "", "peso": _peso_legado(item),
        "subject": _disciplina_efetiva(q),
        "topic": curadoria.topico_canonico(_texto(q.subject), _texto(q.topic)),
        "statement": statement, "contexto": contexto,
        "enunciado": enunciado or ("" if contexto else _texto(q.statement)),
        "option_a": _texto(q.option_a), "option_b": _texto(q.option_b),
        "option_c": _texto(q.option_c), "option_d": _texto(q.option_d),
        "option_e": _texto(q.option_e),
        "resposta": _resposta_legado(item.resposta),
        "marcada_revisar": _marcada_item(item),  # S-677
        "exam_board": _texto(q.exam_board), "year": _ano_legado(q.year),
        "orgao": _texto(q.orgao), "cargo": _texto(q.cargo),
        "nivel": _texto(q.nivel), "fonte": _texto(q.fonte),
    }
    if revelar:
        # S-693: curadoria/arquivada/nao verificada nao revela
        # gabarito nem comentario (nunca inventar gabarito).
        elegivel = _questao_elegivel(q)
        out.update({"correct_option": (_gabarito_respondivel(q)
                                       or _texto(q.correct_option)
                                       or None) if elegivel else None,
                    # S-263: invalida e None (nem acerto nem erro);
                    # bool(None) a mostrava como erro na tela.
                    # S-617: idem acertou em texto legado, pelo CAST.
                    "acertou": _acertou_legado(item),
                    "explanation": _texto(q.explanation) if elegivel else "",
                    "legal_basis": _texto(q.legal_basis) if elegivel else ""})
    return out


def _float_composicao(texto: str):
    valor = float(texto)
    # S-594: 1e999 gravado vira Infinity no loads e sai cru no
    # JSON da tela (invalido); nao-finito vale None, so ele.
    return valor if valor == valor and abs(valor) != float("inf") else None


def _composicao(simulado: Simulado) -> dict:
    # S-452: composicao gravada fora do formato (legado/corrompida)
    # vale {} — json.loads sem guarda derrubava historico/detalhe
    # com 500 para sempre, e lista saia onde a tela espera objeto.
    # S-594: NaN/Infinity legados dentro do objeto (gravados antes
    # do S-153 barrar na escrita, classe S-508) passavam no loads
    # e saiam crus: JSON invalido que o navegador nao abre.
    try:
        dados = json.loads(simulado.composicao or "{}",
                           parse_constant=lambda _c: None,
                           parse_float=_float_composicao)
    except Exception:
        return {}
    return dados if isinstance(dados, dict) else {}


def resumo(db: Session, simulado: Simulado, agora: datetime | None = None) -> dict:
    agora = _agora(agora)
    itens = _itens(db, simulado)
    # S-569: contagem pela resposta/marcada normalizadas
    respondidas = sum(1 for item, _ in itens
                      if _resposta_legado(item.resposta))
    return {
        "id": simulado.id, "status": _status_legado(simulado.status),  # S-580
        "iniciado_em": _iso_z(simulado.iniciado_em),
        "prazo_em": _iso_z(prazo_efetivo(simulado)),
        "entregue_em": _iso_z(simulado.entregue_em),
        # duração/restante da prova COMO ELA COMEÇOU: novo 3h, legado
        # em andamento 3h30 (total/composição idem, vindos dos itens e
        # dos campos gravados — nada é reescrito para 60 no meio).
        "duracao_segundos": duracao_efetiva(simulado),
        "restante_segundos": max(0, min(
            duracao_efetiva(simulado),
            int((prazo_efetivo(simulado) - agora).total_seconds())))
        if _status_legado(simulado.status) == "em_andamento"  # S-580
            and prazo_efetivo(simulado) else 0,
        # S-557: numerico legado fora de tipo nao sai cru (BLOB
        # derrubava o JSON); lixo vale None, tempo clampado.
        "tempo_usado_segundos": _tempo_usado_legado(simulado),
        "tempo_esgotado": _tempo_esgotado_legado(db, simulado),  # S-606
        "total": len(itens), "respondidas": respondidas,
        "em_branco": len(itens) - respondidas,
        "marcadas_revisar": sum(1 for item, _ in itens
                                if _marcada_item(item)),  # S-677
        "total_gerais": _contagem_legado(simulado.total_gerais),
        "total_especificos": _contagem_legado(simulado.total_especificos),
        "nota": _contagem_legado(simulado.nota),
        "nota_maxima": _contagem_legado(simulado.nota_maxima),
        "acertos_gerais": _contagem_legado(simulado.acertos_gerais),
        "acertos_especificos": _contagem_legado(simulado.acertos_especificos),
        "composicao": _composicao(simulado),
    }


def detalhe(db: Session, simulado: Simulado, agora: datetime | None = None) -> dict:
    """Simulado completo: em andamento sem gabarito; entregue com resultado."""
    out = resumo(db, simulado, agora)
    revelar = _status_legado(simulado.status) == "entregue"  # S-580
    out["questoes"] = [_questao_out(item, q, revelar) for item, q in _itens(db, simulado)]
    if revelar:
        out["resultado"] = _resultado(db, simulado)
    return out


def _resultado(db: Session, simulado: Simulado) -> dict:
    itens = _itens(db, simulado)
    por_disciplina: dict[str, dict] = {}
    por_assunto: dict[tuple[str, str], dict] = {}
    erros = []
    for item, q in itens:
        # S-263: invalida (acertou=None) fora dos totais/erros/wrong/
        # accuracy — nao e erro do aluno (entrega ja descontou o
        # peso/total do bloco dela). S-617: pelo CAST, nao pelo ORM.
        acertou = _acertou_legado(item)
        if acertou is None:
            continue
        disciplina = _disciplina_efetiva(q)
        topico = curadoria.topico_canonico(_texto(q.subject), _texto(q.topic))
        for alvo in (por_disciplina.setdefault(
                disciplina, {"subject": disciplina, "total": 0, "correct": 0,
                             "bloco": _bloco_legado(item.bloco) or ""}),  # S-569
                     por_assunto.setdefault(
                (disciplina, topico),
                {"subject": disciplina, "topic": topico,
                 "total": 0, "correct": 0})):
            alvo["total"] += 1
            alvo["correct"] += 1 if acertou else 0
        if not acertou:
            erros.append(_questao_out(item, q, revelar=True))
    def fechar(lista: list[dict]) -> list[dict]:
        for x in lista:
            x["wrong"] = x["total"] - x["correct"]
            x["accuracy"] = round(x["correct"] / x["total"] * 100) if x["total"] else 0
        # mais fracos primeiro; desempate por mais questões
        return sorted(lista, key=lambda x: (x["accuracy"], -x["total"],
                                            x.get("subject", ""), x.get("topic", "")))
    return {
        # S-557: idem resumo — numerico legado nao sai cru.
        "nota": _contagem_legado(simulado.nota),
        "nota_maxima": _contagem_legado(simulado.nota_maxima),
        "acertos_gerais": _contagem_legado(simulado.acertos_gerais),
        "total_gerais": _contagem_legado(simulado.total_gerais),
        "acertos_especificos": _contagem_legado(simulado.acertos_especificos),
        "total_especificos": _contagem_legado(simulado.total_especificos),
        "em_branco": sum(1 for item, _ in itens
                         if not _resposta_legado(item.resposta)  # S-569
                         and _acertou_legado(item) is not None),  # S-617
        "tempo_usado_segundos": _tempo_usado_legado(simulado),
        "tempo_esgotado": _tempo_esgotado_legado(db, simulado),  # S-606
        "por_disciplina": fechar(list(por_disciplina.values())),
        "por_assunto": fechar(list(por_assunto.values())),
        "erros": erros,
        "composicao": _composicao(simulado),
    }


def entregar(db: Session, simulado: Simulado, agora: datetime | None = None,
             tempo_esgotado: bool = False) -> Simulado:
    """Corrige, grava UMA tentativa por questão (branco = erro) e alimenta
    estatísticas/revisão espaçada. Idempotente: já entregue, devolve como
    está, sem duplicar tentativa nem mexer na fila de novo."""
    if _status_legado(simulado.status) == "entregue":  # S-580
        return simulado
    agora = _agora(agora)
    itens = _itens(db, simulado)
    total = len(itens) or 1
    # S-430: iniciado aware normaliza; NULL legado = sem largada
    # conhecida, tempo usado 0 (nao derruba a entrega)
    iniciado = _sem_tz(simulado.iniciado_em)
    tempo_usado = min(duracao_efetiva(simulado),
                      max(0, int((agora - iniciado).total_seconds()))
                      ) if iniciado else 0
    if tempo_esgotado:
        tempo_usado = duracao_efetiva(simulado)
    por_questao = tempo_usado // total  # tempo médio, p/ estatística não zerar
    acertos = {"gerais": 0, "especificos": 0}
    invalidas = {"gerais": 0, "especificos": 0}
    peso_invalidas = 0
    for item, q in itens:
        # S-693: inelegivel (curadoria/arquivada/nao verificada)
        # vira invalida, igual gabarito invalido (S-187/S-263).
        gab = _gabarito_respondivel(q) if _questao_elegivel(q) else None
        bloco = _bloco_legado(item.bloco)  # S-545
        # S-545: resposta vale a letra A-E normalizada ou branco;
        # " a " gravava selected_option fora da letra na tentativa.
        letra = _texto(item.resposta).strip().upper()
        letra = letra if letra in tuple("ABCDE") else None
        # S-187: invalida nao acerta nem erra (None, como S-183);
        # branco em questao valida continua erro.
        acertou = None if gab is None else letra == gab
        item.acertou = acertou
        item._acertou_bruto = acertou  # S-617: leitura na mesma sessao
        if acertou:
            if bloco is not None:
                acertos[bloco] += 1
        elif acertou is None:
            # S-263: peso/total da invalida saem da nota maxima e do
            # total do bloco (desconto abaixo, so nesta entrega —
            # ja entregue retorna no topo e nao e reescrito).
            if bloco is not None:
                invalidas[bloco] += 1
            # S-545: peso em texto lixo vale o peso do bloco
            peso = _duracao_legado(item.peso)
            peso_invalidas += peso if peso and peso > 0 \
                else PESOS.get(bloco, 0)
        tentativa = Attempt(owner_id=simulado.owner_id, question_id=q.id,
                            selected_option=letra, is_correct=acertou,
                            elapsed_seconds=por_questao,
                            timed_out=bool(tempo_esgotado and not letra))
        db.add(tentativa)
        db.flush()
        item.attempt_id = tentativa.id
        revisao_svc.registrar_resultado(db, simulado.owner_id, q.id, acertou, agora)
    simulado.acertos_gerais = acertos["gerais"]
    simulado.acertos_especificos = acertos["especificos"]
    if peso_invalidas:
        # S-545: total/nota_maxima em texto lixo valem 0 no desconto
        simulado.total_gerais = max(
            0, (_duracao_legado(simulado.total_gerais) or 0)
            - invalidas["gerais"])
        simulado.total_especificos = max(
            0, (_duracao_legado(simulado.total_especificos) or 0)
            - invalidas["especificos"])
        simulado.nota_maxima = max(
            0, (_duracao_legado(simulado.nota_maxima) or 0)
            - peso_invalidas)
    simulado.nota = (acertos["gerais"] * PESOS["gerais"]
                     + acertos["especificos"] * PESOS["especificos"])
    simulado.status = "entregue"
    simulado.entregue_em = agora
    simulado.tempo_usado_segundos = tempo_usado
    simulado.tempo_esgotado = bool(tempo_esgotado)
    _datas = _datas_carregadas(simulado)  # S-841
    _datas["entregue_em"] = agora
    db.commit()
    _restaurar_datas(simulado, _datas)
    return simulado


def atual(db: Session, dono: str, agora: datetime | None = None) -> Simulado | None:
    """Simulado em andamento do dono. Se o prazo já zerou, entrega sozinho
    (tempo esgotado) e devolve o entregue — é a entrega automática."""
    agora = _agora(agora)
    # S-841: datas pelo CAST + defer (padrao S-831 no historico)
    # -- o Simulado inteiro estourava no processor DateTime com
    # iniciado/prazo/entregue legados ilegiveis/BLOB e o atual
    # respondia 500 para sempre (criar novo idem, chama atual).
    # Data legivel vale a data; ilegivel vale None, sem inventar.
    linhas = (db.query(Simulado,
                       cast(Simulado.iniciado_em, String),
                       cast(Simulado.prazo_em, String),
                       cast(Simulado.entregue_em, String))
              .options(defer(Simulado.iniciado_em),
                       defer(Simulado.prazo_em),
                       defer(Simulado.entregue_em))
              .filter(Simulado.owner_id == dono, _status_e("em_andamento"))  # S-580
              .order_by(Simulado.id.desc()).all())
    abertos = []
    for aberto, iniciado, prazo, entregue in linhas:
        # Data parseada so na leitura (__dict__, sem dirty): o
        # gravado legado nao e apagado nem reescrito.
        aberto.__dict__["iniciado_em"] = revisao_svc._data_legada(iniciado)
        aberto.__dict__["prazo_em"] = revisao_svc._data_legada(prazo)
        aberto.__dict__["entregue_em"] = revisao_svc._data_legada(entregue)
        abertos.append(aberto)
    simulado = abertos[0] if abertos else None
    if len(abertos) > 1:
        # S-252: corrida de criar() ou reivindicar() pode deixar dois
        # em_andamento do mesmo dono. So o mais novo (o que a tela
        # sempre mostrou) vale; o orfao fecha abandonado, sem
        # tentativa/revisao — senao ele ressuscita depois ou
        # auto-entrega em branco uma prova que o aluno nunca fez.
        for orfao in abertos[1:]:
            orfao.status = "abandonado"
        _datas = _datas_carregadas(simulado)  # S-841
        db.commit()
        _restaurar_datas(simulado, _datas)
    if simulado:
        simulado = reparar_prazo(db, simulado)
        prazo = prazo_efetivo(simulado)
        if prazo and agora >= prazo:
            return entregar(db, simulado, agora, tempo_esgotado=True)
    return simulado


def criar(db: Session, dono: str, owner_acervo: str,
          duracao_segundos: int = DURACAO_PADRAO,
          agora: datetime | None = None,
          rng: random.Random | None = None,
          autorizar_nova=None, formato: str = "dpe-pb") -> tuple[Simulado, bool]:
    """Inicia um simulado novo — ou retoma o que já está em andamento
    (retornou=True), para não perder a prova ao tocar em iniciar de novo.
    duracao_segundos menor que 3h existe só para teste interno; a tela
    sempre usa o padrão do edital. autorizar_nova (S-027) e chamado
    so quando vai criar de verdade, antes de montar (montar varre o
    acervo inteiro); retomada nao chama."""
    agora = _agora(agora)
    existente = atual(db, dono, agora)
    if existente and _status_legado(existente.status) == "em_andamento":  # S-580
        return existente, True
    if autorizar_nova is not None:
        autorizar_nova()
    escolhidas, composicao = montar(db, dono, owner_acervo, rng, formato=formato)
    if not escolhidas:
        raise ValueError("Não há questões com gabarito no acervo para montar o simulado. "
                         "Importe material ou provas anteriores primeiro.")
    duracao = max(5, min(int(duracao_segundos or DURACAO_PADRAO), DURACAO_PADRAO))
    simulado = Simulado(
        owner_id=dono, status="em_andamento", iniciado_em=agora,
        prazo_em=agora + timedelta(seconds=duracao), duracao_segundos=duracao,
        total_gerais=sum(1 for _, b in escolhidas if b == "gerais"),
        total_especificos=sum(1 for _, b in escolhidas if b == "especificos"),
        composicao=json.dumps(composicao, ensure_ascii=False))
    simulado.nota_maxima = (simulado.total_gerais * PESOS["gerais"]
                            + simulado.total_especificos * PESOS["especificos"])
    db.add(simulado)
    db.flush()
    for ordem, (q, bloco) in enumerate(escolhidas, start=1):
        db.add(SimuladoQuestao(simulado_id=simulado.id, question_id=q.id,
                               ordem=ordem, bloco=bloco, peso=PESOS[bloco]))
    db.commit()
    db.refresh(simulado)
    return simulado, False


def historico(db: Session, dono: str, limite: int = 30) -> list[dict]:
    """Simulados entregues, do mais recente para o mais antigo (evolução)."""
    # S-831: datas pelo CAST + defer (padrao S-768) -- o Simulado
    # inteiro estourava no processor DateTime com iniciado/prazo/
    # entregue legados ilegiveis/BLOB e o historico respondia 500
    # para sempre. Data legivel vale a data; ilegivel vale None.
    linhas = (db.query(Simulado,
                       cast(Simulado.iniciado_em, String),
                       cast(Simulado.prazo_em, String),
                       cast(Simulado.entregue_em, String))
              .options(defer(Simulado.iniciado_em),
                       defer(Simulado.prazo_em),
                       defer(Simulado.entregue_em))
              .filter(Simulado.owner_id == dono, _status_e("entregue"))  # S-580
              .order_by(Simulado.entregue_em.desc(), Simulado.id.desc())
              .limit(limite).all())
    resultado = []
    for simulado, iniciado, prazo, entregue in linhas:
        # Data parseada so na leitura (__dict__, sem dirty): o
        # gravado legado nao e apagado nem reescrito.
        simulado.__dict__["iniciado_em"] = revisao_svc._data_legada(iniciado)
        simulado.__dict__["prazo_em"] = revisao_svc._data_legada(prazo)
        simulado.__dict__["entregue_em"] = revisao_svc._data_legada(entregue)
        resultado.append(resumo(db, simulado))
    return resultado
