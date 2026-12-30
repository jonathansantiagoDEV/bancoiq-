"""Saneamento do acervo existente: limpa vazamentos de cabeçalho/rodapé, converte
as disciplinas para os nomes do edital, separa questões com problema e remove
duplicatas. Idempotente: rodar de novo não apaga questão boa.

Nunca apaga registros de source_files (arquivos-fonte) nem o texto extraído deles.
"""
from collections import Counter, defaultdict
from sqlalchemy import String, cast, func, inspect, text
from sqlalchemy.orm import Session
from ..models import Question, Attempt, RevisaoEspacada, SimuladoQuestao, SourceFile, ItemRevisao, DestaqueTexto
from . import curadoria as C

MOTIVO_CONFLITO = "gabarito conflitante"  # P1.5: cópias com gabaritos diferentes


def _inteiro_legado(valor) -> int:
    """S-535: etapa/erros legados fora de tipo (texto "abc", NaN
    float) derrubavam transferir_historico na comparacao/soma
    crua ao fundir duplicata. Texto numerico vale como numero
    (padrao S-509/S-520); lixo/bool vale 0, nunca negativo."""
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


def _bool_legado(valor) -> bool | None:
    # S-716: flag legada em texto ("false") lia True no ORM;
    # afirmativo/negativo explicito vale, resto vale None
    # (padrao S-595/S-678).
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
    bruto = (db.query(cast(coluna, String))
             .filter(modelo.id == linha_id).scalar())
    return _bool_legado(bruto) is True


def _flag_nao_afirmativa(coluna):
    # S-716: arquivada="true" nao casa isnot(True) no SQL e a
    # arquivada entrava no saneamento (podia ser apagada como
    # duplicata); pelo CAST, so afirmativa explicita exclui.
    return func.coalesce(
        func.lower(func.trim(cast(coluna, String))), ""
    ).notin_(("true", "1", "sim"))


def _etapa_legado(valor) -> int:
    # S-535: mesma faixa da fila/card (0..3, S-520/S-532)
    return min(_inteiro_legado(valor), 3)


def _gabarito_valido(q: Question) -> str:
    """S-192: gabarito legado invalido ("F"/" "/alternativa do gabarito
    vazia) nao e gabarito: vale como ausente, senao duplicada com
    gabarito valido vira "conflito" e nada mescla. Minuscula normaliza.
    S-535: nao-texto (int/BLOB) idem vale ausente, sem .strip() cru."""
    bruto = q.correct_option
    gab = bruto.strip().upper() if isinstance(bruto, str) else ""
    if gab not in tuple("ABCDE"):
        return ""
    opcao = C.opcoes_de(q).get(gab)
    return gab if isinstance(opcao, str) and opcao.strip() else ""

COLUNAS_NOVAS = {
    "needs_review": "BOOLEAN DEFAULT FALSE",
    "review_reasons": "TEXT DEFAULT ''",
    "original_subject": "VARCHAR(160) DEFAULT ''",
    "arquivada": "BOOLEAN DEFAULT FALSE",  # P0.3: histórico sem par no reprocessar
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
        con.execute(text("UPDATE questions SET arquivada = FALSE WHERE arquivada IS NULL"))


def curar(q: dict, fonte: str | None = None, generico: bool = False) -> dict:
    """Limpeza + disciplina do edital + validação num dicionário de questão (formato do parser).
    'problems' = o que impede resolver (vai para Questões com problema).
    'warnings' = comentário a revisar (a questão continua no banco)."""
    # S-202: questao malformada (sem "options", options nao-dict,
    # campo nao-texto) e problema de Curadoria, nao crash da
    # importacao inteira. Nao-texto vale vazio, como em problemas().
    _opts = q.get("options") if isinstance(q.get("options"), dict) else {}
    q["options"] = {L: C.limpar_campo(_opts.get(L))
                    if isinstance(_opts.get(L), str) else ""
                    for L in "ABCDE"}
    for _campo in ("statement", "explanation", "subject", "topic",
                   "original_subject"):
        if not isinstance(q.get(_campo), str):
            q[_campo] = ""
    # S-198: gabarito cru nao grava: minuscula normaliza, invalido
    # ("F"/" "/alternativa do gabarito vazia/nao-texto) vale ausente,
    # senao entra answer_verified e some das contagens de pendentes.
    _bruto = q.get("correct")
    _gab = _bruto.strip().upper() if isinstance(_bruto, str) else ""
    q["correct"] = _gab if _gab in tuple("ABCDE") \
        and (q["options"].get(_gab) or "").strip() else None
    q["statement"] = C.limpar_campo(q.get("statement"))
    q["explanation"] = C.limpar_campo(q.get("explanation"), comentario=True)
    q["recovered_comment"] = False
    if q["explanation"] and C.comentario_truncado(q["explanation"]):
        novo = C.recuperar_comentario(q["explanation"], fonte)
        if novo:
            q["explanation"], q["recovered_comment"] = C.limpar_campo(novo, comentario=True), True
    q["original_subject"] = q.get("original_subject") or q.get("subject") or ""
    q["subject"] = C.classificar(q["original_subject"], q.get("topic"), q["statement"], generico=generico)
    topico = C.limpar_rotulo(q.get("topic"))
    q["topic"] = topico if topico and not C.is_label_lixo(topico) else q["subject"]
    q["problems"] = C.problemas(q)
    q["warnings"] = C.avisos(q)
    return q


def motivos(q: dict) -> str:
    return "; ".join(q["problems"] + q["warnings"])


def transferir_historico(db, sai: list[int], fica: int) -> None:
    """Move tentativas, revisão, simulado, cartão de erro e destaques das
    questões `sai` para `fica`, sem violar os índices únicos e sem apagar
    histórico (colisão mantém etapa maior somando erros, como no
    reprocesso do main.py). Não commita. (Helper do Claude, fiscalização
    2026-12-21, estendido aos destaques.)"""
    sai = [i for i in sai if i != fica]
    if not sai:
        return
    db.query(Attempt).filter(Attempt.question_id.in_(sai)).update(
        {Attempt.question_id: fica}, synchronize_session=False)
    for rev in db.query(RevisaoEspacada).filter(RevisaoEspacada.question_id.in_(sai)).all():
        outra = db.query(RevisaoEspacada).filter_by(owner_id=rev.owner_id, question_id=fica).first()
        if outra is None:
            rev.question_id = fica
        else:
            # S-535: etapa/erros fora de tipo nao derrubam a fusao
            if _etapa_legado(rev.etapa) > _etapa_legado(outra.etapa):
                outra.etapa = _etapa_legado(rev.etapa)
                outra.vencimento = rev.vencimento
                outra.acertos_seguidos = _inteiro_legado(rev.acertos_seguidos)
            outra.erros = _inteiro_legado(outra.erros) + _inteiro_legado(rev.erros)
            # S-716: concluida="false" em texto nao conclui
            db.flush()  # fusao anterior entra na leitura
            outra.concluida = bool(
                _flag_linha(db, RevisaoEspacada,
                            RevisaoEspacada.concluida, outra.id)
                and _flag_linha(db, RevisaoEspacada,
                                RevisaoEspacada.concluida, rev.id))
            db.delete(rev)
        db.flush()
    for sq in db.query(SimuladoQuestao).filter(SimuladoQuestao.question_id.in_(sai)).all():
        outra_sq = db.query(SimuladoQuestao).filter_by(
            simulado_id=sq.simulado_id, question_id=fica).first()
        if outra_sq is None:
            sq.question_id = fica
        else:
            if not outra_sq.resposta and sq.resposta:
                outra_sq.resposta, outra_sq.acertou = sq.resposta, sq.acertou
                outra_sq.attempt_id = sq.attempt_id
            db.flush()
            outra_sq.marcada_revisar = bool(
                _flag_linha(db, SimuladoQuestao,
                            SimuladoQuestao.marcada_revisar, outra_sq.id)
                or _flag_linha(db, SimuladoQuestao,
                               SimuladoQuestao.marcada_revisar, sq.id))
            db.delete(sq)
        db.flush()
    for item in db.query(ItemRevisao).filter(
            ItemRevisao.tipo == "erro", ItemRevisao.ref.in_([str(i) for i in sai])).all():
        outro = db.query(ItemRevisao).filter_by(
            owner_id=item.owner_id, tipo="erro", ref=str(fica)).first()
        if outro is None:
            item.ref = str(fica)
        else:
            if _etapa_legado(item.etapa) > _etapa_legado(outro.etapa):
                outro.etapa = _etapa_legado(item.etapa)
                outro.vencimento = item.vencimento
            db.flush()
            outro.concluido = bool(
                _flag_linha(db, ItemRevisao, ItemRevisao.concluido,
                            outro.id)
                and _flag_linha(db, ItemRevisao,
                                ItemRevisao.concluido, item.id))
            db.delete(item)
        db.flush()
    for qid in sai:
        prefixo = f"q:{qid}:"
        for destaque in db.query(DestaqueTexto).filter(
                DestaqueTexto.scope.like(prefixo + "%")).all():
            destaque.scope = f"q:{fica}:" + destaque.scope[len(prefixo):]
    db.flush()


def revalidar(qs: list[Question]) -> None:
    """Recalcula 'com problema' depois que um gabarito separado foi aplicado."""
    for q in qs:
        # S-728: arquivada="false" em texto lia True no ORM e a
        # boa nunca revalidava (needs_review velho prendia na
        # Curadoria); pelo CAST, so afirmativo explicito pula.
        sessao = inspect(q).session if getattr(q, "id", None) else None
        arquivada = (_flag_linha(sessao, Question,
                                 Question.arquivada, q.id)
                     if sessao is not None
                     else _bool_legado(getattr(q, "arquivada", False))
                     is True)
        if arquivada:
            continue  # arquivada não volta ao acervo por revalidação (P0.3)
        d = {"statement": q.statement, "options": C.opcoes_de(q), "correct": q.correct_option, "explanation": q.explanation}
        p, a = C.problemas(d), C.avisos(d)
        # P1.5: marcar gabarito numa cópia não a libera sozinha enquanto o
        # conflito com a duplicata não for resolvido e o saneamento rodar.
        # S-535: review_reasons BLOB/int nao derruba a revalidacao
        if MOTIVO_CONFLITO in (q.review_reasons
                                if isinstance(q.review_reasons, str) else ""):
            p = p + [MOTIVO_CONFLITO + ": cópias com gabaritos diferentes — decidir na Curadoria e rodar o saneamento de novo"]
        q.needs_review = bool(p)
        q.review_reasons = "; ".join(p + a)


def _melhor(qs: list[Question]) -> Question:
    """Fica a cópia sem problema, sem aviso, com comentário mais completo, com gabarito, mais antiga."""
    # S-535: explanation nao-texto vale vazia no desempate
    return sorted(qs, key=lambda q: (bool(q.needs_review), bool(q.review_reasons),
                                     -len(q.explanation if isinstance(q.explanation, str) else ""),
                                     not _gabarito_valido(q), q.id))[0]


# S-250: tokens que mudam o sentido da questao. Quase-igual que difere
# so por negacao/excecao ou numero e questao DISTINTA ("nao pode
# dispensar", "60 dias"), nao duplicata: fundir apagava questao real e
# transferia o historico para a errada.
_TOKENS_CRITICOS = {
    "nao", "nunca", "jamais", "nem", "nenhum", "nenhuma", "exceto",
    "salvo", "apenas", "somente", "sempre", "todo", "toda", "todos",
    "todas", "qualquer", "vedado", "vedada", "proibido", "proibida",
    "obrigatorio", "obrigatoria", "facultativo", "facultativa",
    "antes", "depois", "maior", "menor", "maximo", "minimo",
}


def _criticos(texto_norm: str) -> Counter:
    tokens = texto_norm.split()
    return Counter([t for t in tokens if t in _TOKENS_CRITICOS]
                   + [t for t in tokens if any(c.isdigit() for c in t)])

def _grupos_duplicadas(qs: list[Question]) -> list[list[Question]]:
    """1) chave exata: enunciado normalizado + alternativas normalizadas;
    2) quase iguais: enunciado com similaridade >= 0,90, MESMO gabarito e alternativas
       com similaridade >= 0,80 (a exigência das alternativas evita juntar questões
       diferentes que só têm o mesmo comando, como 'assinale a alternativa correta')."""
    pai = {q.id: q.id for q in qs}

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    def unir(a, b):
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            pai[max(ra, rb)] = min(ra, rb)

    por_chave: dict[str, int] = {}
    for q in qs:
        # S-491: enunciado sem texto nao deduplica — chave vazia
        # igual agrupava questoes com problema distintas e o
        # saneamento apagava todas menos uma.
        if not C.norm(q.statement):
            continue
        k = C.chave(q.statement, C.opcoes_de(q))
        if k in por_chave:
            unir(por_chave[k], q.id)
        else:
            por_chave[k] = q.id
    # quase iguais, comparando só dentro do mesmo gabarito
    from difflib import SequenceMatcher
    info = {q.id: (C.chave(q.statement, {}).split("||")[0], " ".join(C.norm(x) for x in C.opcoes_de(q).values())) for q in qs}
    por_gab: dict[str, list[Question]] = defaultdict(list)
    for q in qs:
        if not C.norm(q.statement):
            continue  # S-491: sem enunciado, nem quase-igual agrupa
        gab = _gabarito_valido(q)
        if gab:
            por_gab[gab].append(q)
    for lista in por_gab.values():
        for i, a in enumerate(lista):
            ea, oa = info[a.id]
            for b in lista[i + 1:]:
                if raiz(a.id) == raiz(b.id):
                    continue
                eb, ob = info[b.id]
                if abs(len(ea) - len(eb)) > 0.2 * max(len(ea), len(eb), 1):
                    continue
                sm = SequenceMatcher(None, ea, eb, autojunk=False)
                if sm.real_quick_ratio() < 0.9 or sm.quick_ratio() < 0.9 or sm.ratio() < 0.9:
                    continue
                if _criticos(ea + " " + oa) != _criticos(eb + " " + ob):
                    continue  # S-250: negacao/numero diferente = outra questao
                if SequenceMatcher(None, oa, ob, autojunk=False).ratio() >= 0.8:
                    unir(a.id, b.id)
    grupos: dict[int, list[Question]] = defaultdict(list)
    for q in qs:
        grupos[raiz(q.id)].append(q)
    return [g for g in grupos.values() if len(g) > 1]


def _generico(db: Session, owner: str) -> bool:
    if owner == "local-dev":
        return False
    from . import banco as _banco
    if _banco.acervo_visivel(db, owner):
        return False
    if owner.startswith("user:"):
        from ..models import User
        import json as _json
        try:
            u = db.get(User, int(owner.split(":", 1)[1]))
            c = _json.loads(getattr(u, "concurso_json", "") or "") if u else None
            if isinstance(c, dict) and str(c.get("preset") or "").strip().lower() == "dpe-pb":
                return False
        except Exception:
            pass
    return True


def sanear(db: Session, owner: str, aplicar: bool) -> dict:
    todas = (db.query(Question).filter_by(owner_id=owner)
             .filter(_flag_nao_afirmativa(Question.arquivada))
             .order_by(Question.id).all())  # arquivada fora (P0.3/S-716)
    fontes = {f.id: f.extracted_text or "" for f in db.query(SourceFile).filter_by(owner_id=owner).all()}
    antes_total = len(todas)
    # S-716: needs_review="false" lia True no ORM e a boa
    # contava bloqueada; leitura pelo CAST p/ texto.
    _curadoria_bruta = dict(
        db.query(Question.id, cast(Question.needs_review, String))
        .filter(Question.id.in_([q.id for q in todas] or [0])).all())
    antes_ativas = sum(
        1 for q in todas
        if _bool_legado(_curadoria_bruta.get(q.id)) is not True)
    estava_bloqueada = {
        q.id: _bool_legado(_curadoria_bruta.get(q.id)) is True
        for q in todas}
    mapa: dict[str, Counter] = defaultdict(Counter)
    limpezas = recuperados = 0

    # 1) limpeza + comentário recuperado do arquivo-fonte + edital + validação
    for q in todas:
        d = {"statement": q.statement, "options": C.opcoes_de(q), "correct": q.correct_option,
             "explanation": q.explanation, "subject": q.subject, "topic": q.topic,
             "original_subject": q.original_subject or q.subject}
        curar(d, fontes.get(q.source_file_id), generico=_generico(db, owner))
        mudou = (d["statement"] != q.statement or any(d["options"][L] != (C.opcoes_de(q)[L] or "") for L in "ABCDE"))
        limpezas += 1 if mudou else 0
        recuperados += 1 if d["recovered_comment"] else 0
        mapa[d["original_subject"]][d["subject"]] += 1
        q.statement = d["statement"]
        q.option_a, q.option_b, q.option_c, q.option_d, q.option_e = (d["options"][L] for L in "ABCDE")
        q.explanation = d["explanation"]
        q.original_subject = d["original_subject"][:160]
        q.subject = d["subject"]
        q.topic = d["topic"]
        q.needs_review = bool(d["problems"])
        q.review_reasons = motivos(d)

    # 2) duplicatas (depois da limpeza)
    grupos = _grupos_duplicadas(todas)
    removidas, conflitos, curadoria_conflito, lista_grupos = 0, 0, 0, []
    ids_removidos: set[int] = set()
    for qs in grupos:
        gabaritos = sorted({g for x in qs if (g := _gabarito_valido(x))})
        quase = len({C.chave(x.statement, C.opcoes_de(x)) for x in qs}) > 1
        if len(gabaritos) > 1:
            # P1.5: gabaritos preenchidos e diferentes = NÃO mesclar nem
            # apagar (o aluno pode ficar estudando a resposta errada). Todas
            # as cópias do grupo vão para a Curadoria, histórico intacto em
            # cada uma; quem decide a letra certa é o dono, não o sistema.
            # Gabarito vazio + preenchido não entra aqui: é complementação.
            conflitos += 1
            curadoria_conflito += len(qs)
            motivo = (f"{MOTIVO_CONFLITO}: cópias com gabaritos diferentes "
                      f"({', '.join(gabaritos)}) — decidir na Curadoria")
            for x in qs:
                x.needs_review = True
                x.review_reasons = "; ".join(
                    [r for r in (x.review_reasons or "").split("; ") if r] + [motivo])
            lista_grupos.append({"fica": qs[0].id, "removidas": [], "conflito": True,
                                 "ids": [x.id for x in qs], "gabaritos": gabaritos,
                                 "disciplina": qs[0].subject,
                                 "criterio": "quase iguais" if quase else "idênticas",
                                 "enunciado": qs[0].statement[:160]})
            continue
        fica = _melhor(qs)
        if gabaritos and not _gabarito_valido(fica):
            # S-192: copia que fica sem gabarito valido herda o unico
            # valido do grupo antes de as outras sairem.
            fica.correct_option = gabaritos[0]
            fica.answer_verified = True
        sai = [x.id for x in qs if x.id != fica.id]
        lista_grupos.append({"fica": fica.id, "removidas": sai, "conflito": False,
                             "disciplina": fica.subject,
                             "criterio": "quase iguais" if quase else "idênticas",
                             "enunciado": fica.statement[:160]})
        # o histórico passa para a cópia que fica (tentativa, revisão,
        # simulado, cartão de erro e destaques — sem apagar nada)
        transferir_historico(db, sai, fica.id)
        for x in qs:
            if x.id != fica.id:
                db.delete(x)
        removidas += len(sai)
        ids_removidos.update(sai)
    db.flush()

    restantes = [q for q in todas if q.id not in ids_removidos]
    ativas = [q for q in restantes if not q.needs_review]
    com_problema = [q for q in restantes if q.needs_review]
    por_disc = Counter(q.subject for q in ativas)
    recup_disc = Counter(q.subject for q in ativas if estava_bloqueada.get(q.id))
    selo = Counter(q.subject for q in ativas if q.review_reasons)
    grupos_prob: dict[str, list[int]] = defaultdict(list)
    for q in com_problema:
        grupos_prob[q.review_reasons.split(";")[0].split(":")[0].strip() or "outro"].append(q.id)

    relatorio = {
        "aplicado": aplicar,
        "antes_total": antes_total,
        "antes_ativas": antes_ativas,
        "duplicadas_removidas": removidas,
        "grupos_com_duplicata": len(grupos),
        "grupos_duplicadas": lista_grupos,
        "campos_limpos": limpezas,
        "comentarios_recuperados": recuperados,
        "depois_total": len(restantes),
        "depois_validas": len(ativas),
        "recuperadas": sum(recup_disc.values()),
        "com_problema": len(com_problema),
        "com_selo_comentario": sum(selo.values()),
        "problemas_por_motivo": [{"motivo": m, "questoes": len(ids), "ids": ids[:50]} for m, ids in grupos_prob.items()],
        "motivos_problema": {m: len(ids) for m, ids in grupos_prob.items()},
        "por_disciplina": [{"disciplina": d, "questoes": por_disc.get(d, 0), "recuperadas": recup_disc.get(d, 0),
                            "comentario_a_revisar": selo.get(d, 0)} for d in C.TODAS],
        "mapa_conversao": [{"rotulo_antigo": k or "(vazio)", "destino": dict(v)}
                           for k, v in sorted(mapa.items(), key=lambda kv: -sum(kv[1].values()))],
        "a_classificar": [{"id": q.id, "numero": q.source_question_number, "rotulo_antigo": q.original_subject,
                           "enunciado": q.statement[:160]} for q in ativas if q.subject == C.A_CLASSIFICAR],
        "exemplos_duplicatas": [{"id_mantido": g["fica"], "copias": len(g.get("ids") or g["removidas"]) + (0 if g.get("ids") else 1), "disciplina": g["disciplina"],
                                 "enunciado": g["enunciado"], "gabaritos_divergentes": bool(g.get("conflito"))} for g in lista_grupos[:15]],
        "grupos_com_gabarito_divergente": conflitos,
        "questoes_curadoria_conflito": curadoria_conflito,
    }
    if aplicar:
        db.commit()
    else:
        db.rollback()
    return relatorio
