"""Modo offline: pacote de questões para o aparelho + sincronização
idempotente das respostas dadas sem internet.

- O pacote traz só questões resolvidas (com gabarito, fora da Curadoria),
  filtradas por disciplina e nível, com teto de quantidade/tamanho para
  não estourar o armazenamento do celular.
- Cada resposta offline nasce no aparelho com um ``client_id`` único.
  A sincronização grava tentativa + revisão espaçada uma única vez por
  (dono, client_id): reenviar a fila devolve "duplicada", nunca duplica.
- Questão que sumiu do acervo ou resposta inválida volta como
  "recusada" com o motivo — o aparelho mantém o registro local e avisa,
  sem perder a resposta do aluno.
"""
import json
import re
from datetime import datetime, timedelta

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from ..models import Attempt, Question
from . import cockpit as cockpit_svc
from . import revisao as revisao_svc

MAX_QUESTOES_PACOTE = 2500
MAX_BYTES_PACOTE = 12 * 1024 * 1024  # ~12 MB de texto no aparelho
MAX_RESPOSTAS_LOTE = 500
CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _texto(valor) -> str:
    """S-214: campo nao-texto vale vazio, nunca o repr via str()."""
    return valor.strip() if isinstance(valor, str) else ""


def _bool_explicito(valor) -> bool:
    """S-214: so true explicito liga (bool True ou texto
    "true"/"1"/"sim"); "false"/lista/0 nao viram True no bool()."""
    if valor is True:
        return True
    return isinstance(valor, str) and valor.strip().lower() in (
        "true", "1", "sim")


def _question_id(valor) -> int | None:
    """S-214: so int nao-bool (ou texto de digitos); True nao
    casa a questao 1, 1.0/lista/dict nao casam nada."""
    # S-489: id fora da faixa do bigint nao casa nada — texto com
    # milhares de digitos estourava o int() e derrubava o lote, e
    # inteiro gigante passava para a query (500 no Postgres).
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor if 1 <= valor <= 9223372036854775807 else None
    if isinstance(valor, str):
        texto = valor.strip()
        if texto.isascii() and texto.isdigit() and len(texto) <= 19:
            numero = int(texto)
            return numero if 1 <= numero <= 9223372036854775807 else None
    return None


def garantir_colunas(engine) -> None:
    """Adiciona attempts.client_id + índice único se faltarem (o projeto
    não usa migrations; idempotente, Postgres e SQLite)."""
    insp = inspect(engine)
    if "attempts" not in insp.get_table_names():
        return
    existentes = {c["name"] for c in insp.get_columns("attempts")}
    with engine.begin() as con:
        if "client_id" not in existentes:
            con.execute(text("ALTER TABLE attempts ADD COLUMN client_id VARCHAR(64)"))
        con.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_attempt_owner_client_idx "
            "ON attempts (owner_id, client_id)"))


def _gabarito_respondivel(q: Question) -> str | None:
    """S-183: gabarito utilizável ou None. Exige enunciado com
    texto, gabarito em A-E (minuscula normaliza) e a alternativa
    do gabarito com texto. Legada/importada fora disso era erro
    garantido no pacote e ao registrar (mesma classe do S-182)."""
    if not (q.statement or "").strip():
        return None
    gab = (q.correct_option or "").strip().upper()
    if gab not in tuple("ABCDE"):
        return None
    if not (getattr(q, f"option_{gab.lower()}", "") or "").strip():
        return None
    return gab


def _questao_dict(q: Question) -> dict:
    # S-368: rotulo pela disciplina EFETIVA canonica, igual ao filtro
    # do pacote (S-009) e as outras telas — subject cru contaminado
    # (Previdenciario gravado, Constitucional pelo prefixo) entrava
    # no pacote DPE-PB rotulado fora do edital no aparelho.
    from . import curadoria as _cur
    subj_ef, top_ef = _cur.corrigir_disciplina(q.subject, q.topic, q.statement)
    return {
        "id": q.id, "subject": _cur.disciplina_canonica(subj_ef),
        "topic": _cur.topico_canonico(subj_ef, top_ef),
        "statement": q.statement,
        "option_a": q.option_a, "option_b": q.option_b,
        "option_c": q.option_c, "option_d": q.option_d,
        "option_e": q.option_e,
        "correct_option": _gabarito_respondivel(q) or q.correct_option,
        "explanation": q.explanation or "",
        "legal_basis": q.legal_basis or "",
        "source_question_number": q.source_question_number,
        "source_file_id": q.source_file_id,
        "review_reasons": q.review_reasons or "",
        "exam_board": q.exam_board or "", "year": q.year,
        "orgao": q.orgao or "", "cargo": q.cargo or "",
        "nivel": q.nivel or "", "fonte": q.fonte or "",
    }


def montar_pacote(db: Session, owner: str, disciplina: str = "",
                  nivel: str = "medio", preset: str | None = None) -> dict:
    """Pacote offline. Levanta ValueError com mensagem para a tela quando
    o filtro passa do teto (aí o aluno escolhe uma disciplina)."""
    q = (db.query(Question)
         .filter(Question.owner_id.in_(owner if isinstance(owner, (list, tuple)) else [owner]),
                 Question.needs_review.isnot(True), Question.arquivada.isnot(True),
                 Question.correct_option.isnot(None)))
    if nivel:
        q = q.filter(Question.nivel == nivel)
    # S-009: filtro de disciplina e corte fora-do-edital pela disciplina
    # EFETIVA (prefixo explicito), igual as outras telas — o subject
    # gravado contaminado nao decide o pacote.
    from . import curadoria as _cur
    alvo = _cur.disciplina_canonica(disciplina) if disciplina else None
    # S-171 (L12): fluxo com aborto no teto — antes carregava e
    # serializava TODAS as questoes so para medir e recusar depois.
    # Tamanho exato do JSON final: 2 (colchetes) + itens + virgulas.
    from . import banco as _banco
    questoes: list[dict] = []
    tamanho = 2
    excluidas_invalidas = 0
    _enunciados_vistos: set = set()
    for x in q.order_by(Question.id.asc()).yield_per(500):
        if alvo is not None and _cur.disciplina_canonica(
                _cur.corrigir_disciplina(x.subject, x.topic, x.statement)[0]) != alvo:
            continue
        if preset == "dpe-pb" and _cur.fora_do_edital_dpe(
                _cur.corrigir_disciplina(x.subject, x.topic, x.statement)[0]):
            continue
        # S-183: so questao respondivel entra no aparelho.
        if _gabarito_respondivel(x) is None:
            excluidas_invalidas += 1
            continue
        # S-312: copia pessoal + copia da base (mesmo enunciado) sao
        # uma so, igual sessao/busca e ao total do banco.status
        # (S-289): dedupe por chave_enunciado, fica a primeira por id
        # (ordem do laco). Enunciado sem chave nao deduplica; so marca
        # quem entrou, entao gemea valida de invalida excluida entra.
        # Duplicada nao conta no teto nem em excluidas_invalidas.
        _chave = _banco.chave_enunciado(x.statement)
        if _chave and _chave in _enunciados_vistos:
            continue
        if _chave:
            _enunciados_vistos.add(_chave)
        item = _questao_dict(x)
        tamanho += len(json.dumps(item, ensure_ascii=False).encode("utf-8"))
        tamanho += 2 if questoes else 0  # separador ", " do json.dumps
        questoes.append(item)
        if len(questoes) > MAX_QUESTOES_PACOTE or tamanho > MAX_BYTES_PACOTE:
            raise ValueError(
                "Esse pacote passa do limite seguro do aparelho "
                f"({MAX_QUESTOES_PACOTE} questões / "
                f"~{MAX_BYTES_PACOTE / 1024 / 1024:.0f} MB). "
                "Escolha uma disciplina para baixar por partes.")
    return {
        "disciplina": disciplina, "nivel": nivel,
        "total": len(questoes), "tamanho_bytes": tamanho,
        "excluidas_invalidas": excluidas_invalidas,
        "baixado_em": datetime.utcnow().isoformat() + "Z",
        "questoes": questoes,
    }


def _quando(valor: str | None, agora: datetime) -> datetime:
    """Instante em que o aluno respondeu offline (para a revisão
    espaçada contar do dia certo). Fora de uma janela sã, usa agora."""
    if not isinstance(valor, str) or not valor.strip():
        return agora
    try:
        dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None) - (dt.utcoffset() or timedelta())
    except (ValueError, TypeError, OverflowError):
        # S-453: extremo do calendario com fuso ("0001-01-01+14:00")
        # passa no fromisoformat e estoura OverflowError na
        # conversao; fora da janela sa vale agora (padrao S-432).
        return agora
    # S-426: futuro (relogio do aparelho adiantado) corta em agora,
    # padrao S-287/S-385 — aceito ate +1 dia, a tentativa futura
    # virava "posterior" e a resposta real seguinte caia em
    # fora_de_ordem sem mexer em fila/card.
    if dt > agora or dt < agora - timedelta(days=365):
        return agora
    return dt


def registrar_resposta(db: Session, dono: str, item: dict,
                       agora: datetime | None = None,
                       autorizar_nova=None) -> dict:
    """Grava UMA resposta (online ou da fila offline) de forma
    idempotente. Não commita. Retorna o destino dela:
    sincronizada | duplicada | recusada (+ motivo)."""
    agora = agora or datetime.utcnow()
    if not isinstance(item, dict):
        return {"client_id": "", "status": "recusada",
                "motivo": "Resposta inválida."}
    bruto_client = item.get("client_id")
    if bruto_client not in (None, "") and not isinstance(bruto_client, str):
        return {"client_id": "", "status": "recusada",
                "motivo": "Identificador da resposta inválido."}
    client_id = _texto(bruto_client)
    if client_id and not CLIENT_ID_RE.fullmatch(client_id):
        return {"client_id": client_id, "status": "recusada",
                "motivo": "Identificador da resposta inválido."}
    if client_id:
        existente = (db.query(Attempt)
                     .filter_by(owner_id=dono, client_id=client_id).first())
        if existente is not None:
            # S-299: retry apos a resposta da 1a chamada se perder na
            # rede devolvia so duplicada, sem gabarito: a tela nao
            # mostrava a correcao justamente no reenvio.
            q_ex = db.query(Question).filter(
                Question.id == existente.question_id).first()
            gab_ex = _gabarito_respondivel(q_ex) if q_ex else None
            verif = bool(q_ex and q_ex.answer_verified and gab_ex)
            return {"client_id": client_id, "status": "duplicada",
                    "attempt_id": existente.id,
                    "is_correct": existente.is_correct,
                    "answer_verified": verif,
                    "correct_option": gab_ex if verif else None}
    bruto_letra = item.get("selected_option")
    if bruto_letra not in (None, "") and not isinstance(bruto_letra, str):
        return {"client_id": client_id, "status": "recusada",
                "motivo": "Alternativa inválida."}
    letra = _texto(bruto_letra).upper() or None
    if letra is not None and letra not in tuple("ABCDE"):
        return {"client_id": client_id, "status": "recusada",
                "motivo": "Alternativa inválida."}
    from . import banco as _banco
    q = (db.query(Question)
         .filter(Question.id == _question_id(item.get("question_id")),
                 Question.owner_id.in_(_banco.owners_visiveis(db, dono))).first())
    if q is None or q.needs_review or q.arquivada:
        # S-115 (M11): questao em curadoria/arquivada nao e resolvivel
        # em tela nenhuma; tentativa nela contaminava estatistica e
        # revisao. Recusa igual a fora do acervo (fila offline descarta).
        return {"client_id": client_id, "status": "recusada",
                "motivo": "Esta questão não está mais no acervo."}
    # S-024: cota so para tentativa que vai gravar de verdade
    # (duplicada e recusada acima nao queimam). Sem autorizacao,
    # volta recusada e o aparelho mantem a resposta p/ subir depois.
    if autorizar_nova is not None and not autorizar_nova():
        return {"client_id": client_id, "status": "recusada",
                "motivo": "Limite de respostas novas por hora atingido. "
                          "Suas respostas continuam guardadas neste "
                          "aparelho e sobem depois."}
    timed_out = _bool_explicito(item.get("timed_out"))
    # S-115 (M11): gabarito nao verificado nao acerta nem erra —
    # tentativa fica no historico sem contaminar estatistica/revisao
    # (mesmo tratamento de questao sem gabarito). S-183: gabarito
    # invalido ("F"/" "/alternativa vazia/enunciado vazio) idem,
    # mesmo com answer_verified; minuscula normaliza e acerta.
    gabarito = _gabarito_respondivel(q)
    correct = None if gabarito is None or not q.answer_verified else (
        letra == gabarito and not timed_out)
    quando = _quando(item.get("respondido_em"), agora)
    bruto_elapsed = item.get("elapsed_seconds")
    try:
        elapsed = 0 if isinstance(bruto_elapsed, bool) else max(
            0, min(int(bruto_elapsed or 0), 86400))
    except (TypeError, ValueError, OverflowError):
        elapsed = 0
    attempt = Attempt(owner_id=dono, client_id=client_id or None,
                      question_id=q.id, selected_option=letra,
                      is_correct=correct, elapsed_seconds=elapsed,
                      timed_out=timed_out, created_at=quando)
    db.add(attempt)
    db.flush()
    # S-247: resposta antiga que sincroniza tarde (ja existe
    # tentativa pontuada POSTERIOR da mesma questao) entra no
    # historico, mas nao mexe em fila/card: erro velho resetava
    # etapa/vencimento e desfazia o avanco do acerto posterior.
    fora_de_ordem = correct is not None and db.query(Attempt).filter(
        Attempt.owner_id == dono, Attempt.question_id == q.id,
        Attempt.id != attempt.id, Attempt.is_correct.isnot(None),
        Attempt.created_at > quando).first() is not None
    revisao = None
    if not fora_de_ordem:
        revisao = revisao_svc.registrar_resultado(
            db, dono, q.id, correct, agora=quando)
        # Ciclo erro->aprendizado: erro vira card de revisão do
        # tópico; acerto vencido avança/conclui o card (sem duplicar).
        if correct is False:
            cockpit_svc.registrar_erro(db, dono, q, agora=quando)
        elif correct is True:
            cockpit_svc.registrar_acerto(db, dono, q.id, agora=quando)
    return {"client_id": client_id, "status": "sincronizada",
            "attempt_id": attempt.id, "is_correct": correct,
            "answer_verified": bool(q.answer_verified and gabarito),
            "correct_option": gabarito if q.answer_verified else None,
            "revisao": revisao, "fora_de_ordem": fora_de_ordem}


def sincronizar(db: Session, dono: str, respostas: list[dict],
                autorizar_nova=None) -> dict:
    """Lote da fila offline, na ordem em que o aluno respondeu (a
    sequência importa para a revisão espaçada). Commita uma vez."""
    if not isinstance(respostas, (list, tuple)):
        raise ValueError("Lote de respostas inválido.")
    if len(respostas) > MAX_RESPOSTAS_LOTE:
        raise ValueError(
            f"Lote grande demais ({len(respostas)} respostas). "
            f"Envie no máximo {MAX_RESPOSTAS_LOTE} por vez.")
    # S-177 (L20): ordenar pelo INSTANTE, nao pela string — com fusos
    # diferentes a ordem lexicografica troca a sequencia ("10:00-03:00"
    # = 13:00Z vem depois de "12:00Z"). Sem data/invalida vai para o
    # fim, estavel na ordem de chegada; _quando ja saneia a janela.
    _agora_sync = datetime.utcnow()
    ordenadas = sorted(
        respostas,
        key=lambda r: (_quando(r.get("respondido_em"), _agora_sync)
                       if isinstance(r, dict) and r.get("respondido_em")
                       else datetime.max))
    resultados = [registrar_resposta(db, dono, item,
                                     autorizar_nova=autorizar_nova)
                  for item in ordenadas]
    db.commit()
    return {
        "resultados": resultados,
        "sincronizadas": sum(1 for r in resultados
                             if r["status"] == "sincronizada"),
        "duplicadas": sum(1 for r in resultados
                          if r["status"] == "duplicada"),
        "recusadas": [r for r in resultados if r["status"] == "recusada"],
    }
