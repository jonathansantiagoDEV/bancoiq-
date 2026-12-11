"""Saneamento do acervo existente: limpa vazamentos de cabeçalho/rodapé, converte
as disciplinas para os nomes do edital, separa questões com problema e remove
duplicatas. Idempotente: rodar de novo não apaga questão boa.

Nunca apaga registros de source_files (arquivos-fonte) nem o texto extraído deles.
"""
from collections import Counter, defaultdict
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from ..models import Question, Attempt
from . import curadoria as C

COLUNAS_NOVAS = {
    "needs_review": "BOOLEAN DEFAULT FALSE",
    "review_reasons": "TEXT DEFAULT ''",
    "original_subject": "VARCHAR(160) DEFAULT ''",
}


def garantir_colunas(engine) -> None:
    """O projeto não usa migrations: adiciona as colunas novas se ainda não existem."""
    insp = inspect(engine)
    if "questions" not in insp.get_table_names():
        return
    existentes = {c["name"] for c in insp.get_columns("questions")}
    with engine.begin() as con:
        for nome, tipo in COLUNAS_NOVAS.items():
            if nome not in existentes:
                con.execute(text(f"ALTER TABLE questions ADD COLUMN {nome} {tipo}"))
        con.execute(text("UPDATE questions SET needs_review = FALSE WHERE needs_review IS NULL"))


def curar(q: dict) -> dict:
    """Aplica limpeza + disciplina do edital + validação num dicionário de questão
    (formato do parser). Devolve o mesmo dicionário com 'problems' e 'original_subject'."""
    q["options"] = {L: C.limpar_campo(q["options"].get(L)) for L in "ABCDE"}
    q["statement"] = C.limpar_campo(q.get("statement"))
    q["explanation"] = C.limpar_campo(q.get("explanation"), comentario=True)
    q["original_subject"] = q.get("original_subject") or q.get("subject") or ""
    q["subject"] = C.classificar(q["original_subject"], q.get("topic"), q["statement"])
    if C.is_label_lixo(q.get("topic")):
        q["topic"] = q["subject"]
    q["problems"] = C.problemas(q)
    return q


def revalidar(qs: list[Question]) -> None:
    """Recalcula 'com problema' depois que um gabarito separado foi aplicado."""
    for q in qs:
        p = C.problemas({"statement": q.statement, "options": C.opcoes_de(q),
                         "correct": q.correct_option, "explanation": q.explanation})
        q.needs_review = bool(p)
        q.review_reasons = "; ".join(p)


def _melhor(qs: list[Question]) -> Question:
    """Fica a cópia sem problema, com comentário mais completo, com gabarito, mais antiga."""
    return sorted(qs, key=lambda q: (bool(q.needs_review), -len(q.explanation or ""),
                                     q.correct_option is None, q.id))[0]


def sanear(db: Session, owner: str, aplicar: bool) -> dict:
    todas = db.query(Question).filter_by(owner_id=owner).order_by(Question.id).all()
    antes_total = len(todas)
    antes_por_rotulo = Counter(q.subject for q in todas)
    mapa: dict[str, Counter] = defaultdict(Counter)
    limpezas = 0

    # 1) limpeza + edital + validação
    for q in todas:
        d = {"statement": q.statement, "options": C.opcoes_de(q), "correct": q.correct_option,
             "explanation": q.explanation, "subject": q.subject, "topic": q.topic,
             "original_subject": q.original_subject or q.subject}
        curar(d)
        mudou = (d["statement"] != q.statement or d["explanation"] != (q.explanation or "")
                 or any(d["options"][L] != (C.opcoes_de(q)[L] or "") for L in "ABCDE"))
        limpezas += 1 if mudou else 0
        mapa[d["original_subject"]][d["subject"]] += 1
        q.statement = d["statement"]
        q.option_a, q.option_b, q.option_c, q.option_d, q.option_e = (d["options"][L] for L in "ABCDE")
        q.explanation = d["explanation"]
        q.original_subject = d["original_subject"]
        q.subject = d["subject"]
        q.topic = d["topic"]
        q.needs_review = bool(d["problems"])
        q.review_reasons = "; ".join(d["problems"])

    # 2) duplicatas
    grupos: dict[str, list[Question]] = defaultdict(list)
    for q in todas:
        grupos[C.chave(q.statement, C.opcoes_de(q))].append(q)
    removidas, conflitos, exemplos = 0, 0, []
    ids_removidos: set[int] = set()
    removidas_por_disc: Counter = Counter()
    for qs in grupos.values():
        if len(qs) < 2:
            continue
        fica = _melhor(qs)
        gabs = {x.correct_option for x in qs if x.correct_option}
        if len(gabs) > 1:
            conflitos += 1
        if len(exemplos) < 15:
            exemplos.append({"id_mantido": fica.id, "copias": len(qs), "disciplina": fica.subject,
                             "enunciado": fica.statement[:140], "gabaritos_divergentes": len(gabs) > 1})
        sai = [x.id for x in qs if x.id != fica.id]
        # o histórico de respostas passa para a cópia que fica (desempenho não se perde)
        db.query(Attempt).filter(Attempt.question_id.in_(sai)).update(
            {Attempt.question_id: fica.id}, synchronize_session=False)
        for x in qs:
            if x.id != fica.id:
                removidas_por_disc[fica.subject] += 1
                db.delete(x)
        removidas += len(sai)
        ids_removidos.update(sai)
    db.flush()

    restantes = [q for q in todas if q.id not in ids_removidos]
    validas = [q for q in restantes if not q.needs_review]
    com_problema = [q for q in restantes if q.needs_review]
    por_disc = Counter(q.subject for q in validas)
    motivos = Counter(m.split(":")[0] for q in com_problema for m in (q.review_reasons or "").split("; ") if m)

    relatorio = {
        "aplicado": aplicar,
        "antes_total": antes_total,
        "duplicadas_removidas": removidas,
        "grupos_com_duplicata": sum(1 for g in grupos.values() if len(g) > 1),
        "grupos_com_gabarito_divergente": conflitos,
        "campos_limpos": limpezas,
        "depois_total": len(restantes),
        "depois_validas": len(validas),
        "com_problema": len(com_problema),
        "motivos_problema": dict(motivos),
        "por_disciplina": [{"disciplina": d, "questoes": por_disc.get(d, 0)} for d in C.TODAS],
        "removidas_por_disciplina": dict(removidas_por_disc),
        "rotulos_antes": dict(antes_por_rotulo),
        "mapa_conversao": [{"rotulo_antigo": k or "(vazio)", "destino": dict(v)}
                           for k, v in sorted(mapa.items(), key=lambda kv: -sum(kv[1].values()))],
        "a_classificar": [{"id": q.id, "numero": q.source_question_number, "rotulo_antigo": q.original_subject,
                           "enunciado": q.statement[:160]} for q in validas if q.subject == C.A_CLASSIFICAR],
        "exemplos_duplicatas": exemplos,
    }
    if aplicar:
        db.commit()
    else:
        db.rollback()
    return relatorio
