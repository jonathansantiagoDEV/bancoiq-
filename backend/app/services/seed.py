"""Seed do acervo auditado (332 questões deduplicadas, classificação v2).

Comportamento (S-090, auditoria G3 — cuidado máximo com dados):
- Mesmo SHA já aplicado (boot/redeploy comum): NADA acontece. Antes o
  código reaplicava os 332 itens a cada subida mesmo com SHA igual:
  sobrescrevia correção manual (disciplina/tópico/enunciado/
  alternativas/gabarito/comentário), forçava needs_review=False,
  limpava legal_basis, ressuscitava questão apagada e apagava as
  tentativas de item que saísse do seed.
- Versão nova do seed (SHA mudou): só insere item faltante e, nas
  questões que já existem, só PREENCHE campo vazio/placeholder
  ("A classificar"/"Não classificado") — nunca sobrescreve valor
  gravado, nunca limpa curadoria/legal_basis, nunca apaga questão
  nem tentativa (item que sai do seed fica no acervo como está).
  Gabarito só é preenchido se estiver vazio; divergência entre o
  gravado e o seed é decisão de quem corrigiu, não do boot.
- Primeira aplicação (nenhum marcador): insere os itens que ainda
  não existem no acervo do dono, sem apagar nada do que já houver
  (antes substituía o acervo inteiro do dono).

Limite honesto: sem registro de exclusões, numa troca de versão do
seed um item apagado à mão e ainda presente no arquivo novo volta
como faltante. No boot comum (mesmo SHA) nada ressuscita.

Para desativar: variável de ambiente SEED_ACERVO=false.
"""
import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from ..models import ImportStatus, Question, SourceFile
from . import curadoria

log = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "banco-questoes-deduplicado.json"
SEED_NAME = "banco-questoes-deduplicado.json (acervo auditado)"

_PLACEHOLDERS = {"", "a classificar", "não classificado", "não classificada"}


def _load() -> tuple[bytes, list[dict]]:
    raw = SEED_PATH.read_bytes()
    items = json.loads(raw.decode("utf-8"))
    if not isinstance(items, list):
        return raw, []
    # Item malformado não derruba o boot nem o seed inteiro (S-194).
    return raw, [item for item in items if isinstance(item, dict)]


def _gabarito_valido(q: Question, gab) -> str | None:
    """Letra normalizada só se A-E e a alternativa tem texto na
    questão; gab fora disso ("F"/" "/não-texto/alternativa vazia)
    vale ausente — nunca vira gabarito conferido (S-194)."""
    if not isinstance(gab, str):
        return None
    letra = gab.strip().upper()
    if letra not in "ABCDE" or len(letra) != 1:
        return None
    if not (getattr(q, f"option_{letra.lower()}", "") or "").strip():
        return None
    return letra


def _problemas_estruturais(q: Question) -> list[str]:
    """S-527: defeito estrutural (alternativa duplicada/faltando,
    enunciado curto/vazado) segundo a Curadoria, sem o "sem
    gabarito" -- esse ja tem motivo proprio no seed."""
    return [p for p in curadoria.problemas({
        "statement": q.statement, "options": curadoria.opcoes_de(q),
        "correct": q.correct_option}) if p != "sem gabarito válido"]


def _texto(valor) -> str:
    # S-281: campo nao-texto do seed (lista/dict) vale vazio; antes
    # lista[:120] gravava lista na coluna e enunciado em lista
    # quebrava a chave de dedup/boot.
    return valor if isinstance(valor, str) else ""


def _apply_item(q: Question, item: dict) -> None:
    """Preenche questão NOVA a partir do item do seed (só inserção)."""
    alts = item.get("alts")
    if not isinstance(alts, dict):
        alts = {}
    _num = item.get("id") or item.get("num") or ""
    q.source_question_number = (str(_num) if isinstance(_num, (str, int))
                                and not isinstance(_num, bool) else "")[:40]
    q.subject = (_texto(item.get("disciplina_edital")) or "A classificar")[:120]
    q.topic = (_texto(item.get("topico")) or "Não classificado")[:160]
    q.statement = _texto(item.get("enunciado"))
    q.option_a = _texto(alts.get("A"))
    q.option_b = _texto(alts.get("B"))
    q.option_c = _texto(alts.get("C"))
    q.option_d = _texto(alts.get("D"))
    q.option_e = _texto(alts.get("E"))
    q.explanation = _texto(item.get("comentario"))
    q.legal_basis = ""
    # Gabarito inválido/ausente no seed: questão entra sem gabarito e
    # vai para a Curadoria, nunca conferida impossível de acertar.
    q.correct_option = _gabarito_valido(q, item.get("gab"))
    # S-527: gabarito presente nao verifica questao com problema
    # estrutural; ela entra para revisao com o motivo, nao como
    # conferida impossivel de acertar.
    problemas = _problemas_estruturais(q)
    q.answer_verified = q.correct_option is not None and not problemas
    q.needs_review = q.correct_option is None or bool(problemas)
    # Fase 1: o acervo auditado é o material do John, nível médio.
    if not (getattr(q, "nivel", "") or ""):
        q.nivel = "medio"
    if not (getattr(q, "fonte", "") or ""):
        q.fonte = "material_john"
    motivos = []
    if q.correct_option is None:
        motivos.append("gabarito ausente ou inválido no seed")
    motivos.extend(problemas)
    if item.get("comentario_truncado"):
        motivos.append("comentário a revisar")
    q.review_reasons = "; ".join(motivos)
    q.original_subject = _texto(item.get("header"))[:160]


def _new_question(owner: str, marker_id: int, item: dict) -> Question:
    q = Question(owner_id=owner, source_file_id=marker_id)
    _apply_item(q, item)
    return q


def _vazio(valor) -> bool:
    return (valor or "").strip().lower() in _PLACEHOLDERS


def _preencher_vazios(q: Question, item: dict) -> bool:
    """Versão nova do seed numa questão existente: só preenche campo
    vazio/placeholder. Valor gravado (correção manual ou não) nunca é
    sobrescrito; curadoria e base legal nunca são limpas."""
    alts = item.get("alts")
    if not isinstance(alts, dict):
        alts = {}
    mudou = False

    def preencher(campo: str, valor, limite: int | None = None) -> None:
        nonlocal mudou
        valor = _texto(valor)
        if valor and _vazio(getattr(q, campo, "")):
            setattr(q, campo, valor[:limite] if limite else valor)
            mudou = True

    preencher("subject", item.get("disciplina_edital"), 120)
    preencher("topic", item.get("topico"), 160)
    preencher("statement", item.get("enunciado"))
    for letra in "ABCDE":
        preencher(f"option_{letra.lower()}", alts.get(letra, ""))
    preencher("explanation", item.get("comentario"))
    preencher("original_subject", item.get("header"), 160)
    preencher("nivel", "medio")
    preencher("fonte", "material_john")
    # Gabarito gravado válido (correção manual) nunca é sobrescrito;
    # minúsculo válido só normaliza. Inválido/ausente vale vazio e só
    # recebe gab válido do seed — gab inválido nunca confere (S-194).
    gravado = _gabarito_valido(q, q.correct_option)
    if gravado is not None:
        if q.correct_option != gravado:
            # Só normaliza a caixa; answer_verified gravado não muda.
            q.correct_option = gravado
            mudou = True
    else:
        gab_seed = _gabarito_valido(q, item.get("gab"))
        if gab_seed is not None:
            q.correct_option = gab_seed
            mudou = True
            # S-527: com problema estrutural o gabarito preenchido
            # nao verifica nem tira da revisao; o motivo entra.
            problemas = _problemas_estruturais(q)
            q.answer_verified = not problemas
            # S-281: gabarito preenchido resolve o motivo que mandou
            # para a Curadoria; needs_review ficava ligado para
            # sempre mesmo com gabarito conferido. So sai esse
            # motivo; outro motivo gravado mantem a revisao.
            motivos = [m.strip() for m in (q.review_reasons or "").split(";")
                       if m.strip()
                       and m.strip() != "gabarito ausente ou inválido no seed"]
            for problema in problemas:
                if problema not in motivos:
                    motivos.append(problema)
            q.review_reasons = "; ".join(motivos)
            q.needs_review = bool(motivos)
    return mudou


def ensure_seed(db: Session, owner: str) -> dict:
    """Garante o acervo auditado sem apagar importações nem progresso."""
    if not SEED_PATH.exists():
        log.warning("Seed não encontrado em %s; acervo mantido como está.", SEED_PATH)
        return {"applied": False, "reason": "arquivo de seed ausente"}
    raw, items = _load()
    digest = hashlib.sha256(raw).hexdigest()

    # Marcadores de seed já aplicados (qualquer versão anterior).
    markers = (
        db.query(SourceFile)
        .filter(SourceFile.owner_id == owner, SourceFile.original_name == SEED_NAME)
        .order_by(SourceFile.id)
        .all()
    )
    current = next((m for m in markers if m.sha256 == digest), None)

    if current is not None:
        # Boot comum: mesma versão já aplicada, não toca em nada —
        # correção manual fica, apagada não ressuscita, tentativa fica.
        total = db.query(Question).filter_by(owner_id=owner).count()
        return {"applied": False, "reason": "seed já aplicado", "total": total}

    if markers:
        # Versão nova do seed: insere faltante, preenche vazio, nunca
        # sobrescreve nem apaga (questão fora do seed novo fica).
        marker = markers[0]
        seed_questions = (
            db.query(Question)
            .filter(Question.owner_id == owner,
                    Question.source_file_id.in_([m.id for m in markers]))
            .all()
        )
        by_number = {q.source_question_number: q for q in seed_questions
                     if q.source_question_number}
        by_key = {curadoria.chave(q.statement, curadoria.opcoes_de(q)): q
                  for q in seed_questions}
        # S-427: questao identica que o dono ja tinha antes da
        # primeira aplicacao nao foi inserida nem vinculada ao
        # marcador; sem olhar o acervo inteiro do dono, a versao
        # nova inseria a copia. Casa por enunciado+alternativas
        # (nunca so pelo numero, que pode ser de outra importacao)
        # e sem trocar o source_file_id dela.
        by_key_geral: dict = {}
        for q_geral in (db.query(Question)
                        .filter(Question.owner_id == owner)
                        .order_by(Question.id).all()):
            by_key_geral.setdefault(
                curadoria.chave(q_geral.statement,
                                curadoria.opcoes_de(q_geral)), q_geral)

        updated = inserted = 0
        for item in items:
            number = str(item.get("id") or item.get("num") or "")[:40]
            q = by_number.get(number)
            do_geral = False
            if q is None:
                alts = item.get("alts") if isinstance(item.get("alts"), dict) else {}
                key = curadoria.chave(_texto(item.get("enunciado")),
                                      {k: _texto(v) for k, v in alts.items()})
                q = by_key.get(key)
                if q is None:
                    q = by_key_geral.get(key)
                    do_geral = q is not None
            if q is None:
                q = _new_question(owner, marker.id, item)
                db.add(q)
                db.flush()
                inserted += 1
                if number:
                    by_number[number] = q
                # S-281: duplicata do mesmo item no arquivo novo
                # inseria de novo (by_key nao era atualizado).
                by_key[curadoria.chave(q.statement, curadoria.opcoes_de(q))] = q
            else:
                if _preencher_vazios(q, item):
                    updated += 1
                if not do_geral:  # S-427: pre-existente nao muda de dono de arquivo
                    q.source_file_id = marker.id

        # Consolida marcadores antigos no principal com o SHA novo.
        for extra in markers:
            if extra.id != marker.id:
                db.query(Question).filter_by(source_file_id=extra.id).update(
                    {"source_file_id": marker.id}, synchronize_session=False)
                db.delete(extra)
        marker.sha256 = digest
        marker.stored_path = str(SEED_PATH)
        marker.status = ImportStatus.completed
        db.commit()
        total = db.query(Question).filter_by(owner_id=owner).count()
        log.info("Seed novo aplicado sem sobrescrever: %d preenchidas, "
                 "%d inseridas; total do acervo %d (nada apagado).",
                 updated, inserted, total)
        return {"applied": True, "mode": "update_in_place", "updated": updated,
                "inserted": inserted, "removed": 0, "total": total}

    # Primeira aplicação: insere o que falta, sem apagar o acervo que
    # o dono já tiver (importações e progresso intactos).
    existentes = db.query(Question).filter_by(owner_id=owner).all()
    chaves = {curadoria.chave(q.statement, curadoria.opcoes_de(q))
              for q in existentes}
    marker = SourceFile(
        owner_id=owner,
        original_name=SEED_NAME,
        stored_path=str(SEED_PATH),
        mime_type="application/json",
        sha256=digest,
        extracted_text="",
        status=ImportStatus.completed,
    )
    db.add(marker)
    db.flush()

    inserted = 0
    for item in items:
        alts = item.get("alts") if isinstance(item.get("alts"), dict) else {}
        key = curadoria.chave(_texto(item.get("enunciado")),
                              {k: _texto(v) for k, v in alts.items()})
        if key in chaves:
            continue
        q = _new_question(owner, marker.id, item)
        db.add(q)
        chaves.add(key)
        inserted += 1
    db.commit()
    total = db.query(Question).filter_by(owner_id=owner).count()
    log.info("Seed aplicado: %d inseridas, total %d (nada apagado).",
             inserted, total)
    return {"applied": True, "mode": "first_apply", "total": total,
            "inserted": inserted, "replaced": 0, "attempts_restored": 0}
