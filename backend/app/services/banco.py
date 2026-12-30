"""Isolamento do banco de questões por usuário.

Regra: cada dono (conta 'user:<id>' ou visitante 'aluno:<id>') enxerga
SÓ as questões dele (owner_id = dono). O acervo base compartilhado
(owner 'local-dev') é um catálogo opcional e gratuito: entra no banco
da pessoa apenas quando ela ativa (POST /banco/ativar-base). Conta nova
nasce zerada — progresso, revisões, simulados, mapas, marcações e notas
já eram por dono; agora o banco de questões também é.

Preservação: na primeira subida desta versão, contas que já existiam
ganham a base ativada (o banco que elas já usavam continua lá, intacto)
e um marcador impede repetir isso em deploys futuros — conta criada
depois nasce zerada para sempre, até ativar por vontade própria.
Visitante antigo com respostas registradas também mantém a base.
"""
from datetime import datetime
from sqlalchemy import String, cast, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..models import Attempt, BancoUsuario, Question, User
from . import curadoria

OWNER_BASE = "local-dev"
_MARCADOR = "__migracao_banco_usuario__"


def migrar_legado(db: Session) -> None:
    """Uma única vez: contas pré-existentes mantêm o banco que já tinham."""
    if db.get(BancoUsuario, _MARCADOR) is not None:
        return
    agora = datetime.utcnow()
    for (uid,) in db.query(User.id).all():
        dono = f"user:{uid}"
        if db.get(BancoUsuario, dono) is None:
            db.add(BancoUsuario(owner_id=dono, base_ativada=True,
                                ativado_em=agora))
    db.add(BancoUsuario(owner_id=_MARCADOR, base_ativada=False))
    db.commit()


def _base_ativada_gravada(db: Session, dono: str) -> bool | None:
    """None = sem linha. S-653: leitura pelo CAST p/ texto --
    base_ativada legada em texto ("false") virava True no bool()
    do ORM e a base compartilhada vazava para quem nunca ativou.
    So afirmativa explicita ativa (padrao S-641)."""
    bruto = (db.query(cast(BancoUsuario.base_ativada, String))
             .filter(BancoUsuario.owner_id == dono).scalar())
    if bruto is None and db.get(BancoUsuario, dono) is None:
        return None
    return isinstance(bruto, str) and bruto.strip().lower() in (
        "true", "1", "sim")


def base_ativada(db: Session, dono: str) -> bool:
    gravada = _base_ativada_gravada(db, dono)
    if gravada is not None:
        return gravada
    # Visitante de antes desta versão, com progresso real neste aparelho:
    # o banco que ele já usava continua visível (nada some debaixo dele).
    if dono.startswith("aluno:") and db.query(Attempt.id).filter(
            Attempt.owner_id == dono).first() is not None:
        db.add(BancoUsuario(owner_id=dono, base_ativada=True,
                            ativado_em=datetime.utcnow()))
        try:
            db.commit()
        except IntegrityError:
            # S-172 (L17): outra leitura simultanea gravou a mesma PK
            # entre a checagem e o commit; reler em vez de estourar 500.
            db.rollback()
            return _base_ativada_gravada(db, dono) or False
        return True
    return False


def owners_visiveis(db: Session, dono: str) -> list[str]:
    """Donos cujas questões este usuário pode ver/resolver."""
    if dono == OWNER_BASE:
        return [OWNER_BASE]
    owners = [dono]
    if base_ativada(db, dono):
        owners.append(OWNER_BASE)
    return owners


def ativar_base(db: Session, dono: str, autorizar_nova=None) -> dict:
    # S-039: autorizar_nova e chamado so quando a ativacao e nova
    # (linha vai nascer ou base ainda nao ativada) — repetir com a
    # base ja ativada, inclusive visitante antigo reconhecido em
    # base_ativada, nao queima cota. Sem isto, visitante trocando o
    # id do aparelho gravava uma linha BancoUsuario por id, sem teto.
    if base_ativada(db, dono):
        return status(db, dono)
    if autorizar_nova is not None:
        autorizar_nova()
    linha = db.get(BancoUsuario, dono)
    if linha is None:
        linha = BancoUsuario(owner_id=dono)
        db.add(linha)
    linha.base_ativada = True
    linha.ativado_em = datetime.utcnow()
    db.commit()
    return status(db, dono)


def _flag_nao_afirmativa(coluna):
    # S-690: flag em texto ("true") nao casa isnot(True) no SQL
    # e curadoria/arquivada contava como disponivel no status;
    # pelo CAST, so afirmativa explicita exclui (padrao S-641).
    return func.coalesce(
        func.lower(func.trim(cast(coluna, String))), ""
    ).notin_(("true", "1", "sim"))


def status(db: Session, dono: str) -> dict:
    pessoal = (db.query(func.count(Question.id))
               .filter(Question.owner_id == dono,
                       _flag_nao_afirmativa(Question.needs_review),
                       _flag_nao_afirmativa(Question.arquivada)).scalar() or 0)
    base = (db.query(func.count(Question.id))
            .filter(Question.owner_id == OWNER_BASE,
                    _flag_nao_afirmativa(Question.needs_review),
                    _flag_nao_afirmativa(Question.arquivada)).scalar() or 0)
    ativada = base_ativada(db, dono)
    total = pessoal + (base if ativada else 0)
    if ativada and dono != OWNER_BASE and pessoal and base:
        # S-289: copia pessoal + copia da base da mesma questao sao
        # uma so na sessao/busca (deduplicar_questoes); o total nao
        # pode contar duas. Enunciado vazio conta por linha.
        enunciados = [e for (e,) in db.query(Question.statement)
                      .filter(Question.owner_id.in_([dono, OWNER_BASE]),
                              _flag_nao_afirmativa(Question.needs_review),
                              _flag_nao_afirmativa(Question.arquivada)).all()]
        chaves = [chave_enunciado(e) for e in enunciados]
        total = len({c for c in chaves if c}) + sum(1 for c in chaves if not c)
    return {"base_ativada": ativada, "questoes_pessoais": pessoal,
            "questoes_base": base, "total": total}


# ------------------------------------------- sessão filtrada e dedupe
# Diagnóstico da mistura "Direitos Humanos trazendo Idoso/Administrativo"
# e da mesma questão duplicada na sessão/busca:
# 1) O filtro de disciplina NÃO é frouxo nem completa com outra matéria
#    (metadados.aplicar_filtros casa apelidos exatos da disciplina
#    canônica; a tela Resolver filtra subject === filtro). Questão de
#    outro conteúdo numa sessão filtrada é classificação gravada
#    (subject errado na linha) ou seleção por ids ativa (poolIds) —
#    não é este serviço completando a sessão.
# 2) Duplicidade: com a base ativada, owners_visiveis devolve
#    [dono, OWNER_BASE]; a mesma questão importada no acervo pessoal e
#    presente na base são DUAS linhas (ids diferentes, mesmo enunciado)
#    e apareciam duas vezes na sessão e na busca.
# As guardas abaixo são a regra única para sessão e busca: disciplina
# pedida é exata (canônica), falta de questão é declarada (nunca
# completada com outra disciplina) e duplicata cai por id e por
# enunciado normalizado. São funções puras sobre objetos Question ou
# dicts equivalentes, para a rota aplicar sem mudar o contrato.

def chave_enunciado(statement: str | None) -> str:
    """Enunciado normalizado (minúsculas, sem acento/pontuação) — a
    chave de duplicata entre linhas de donos diferentes."""
    return curadoria.norm(statement)


def _campo(questao, nome: str):
    return questao.get(nome) if isinstance(questao, dict) \
        else getattr(questao, nome, None)


def deduplicar_questoes(questoes: list) -> list:
    """Remove repetidas por id e por enunciado normalizado, mantendo a
    primeira ocorrência e a ordem. Enunciado vazio só deduplica por id
    (sem texto não dá para afirmar que é a mesma questão)."""
    saida = []
    ids_vistos: set = set()
    enunciados_vistos: set[str] = set()
    for q in questoes or []:
        qid = _campo(q, "id")
        if qid is not None and qid in ids_vistos:
            continue
        chave = chave_enunciado(_campo(q, "statement")
                                or _campo(q, "trecho") or "")
        if chave and chave in enunciados_vistos:
            continue
        if qid is not None:
            ids_vistos.add(qid)
        if chave:
            enunciados_vistos.add(chave)
        saida.append(q)
    return saida


def filtrar_disciplina(questoes: list, disciplina: str) -> list:
    """Só a disciplina pedida (comparação canônica: apelido antigo
    conta como a disciplina do edital). NUNCA completa com outra."""
    alvo = curadoria.disciplina_canonica(disciplina)
    return [q for q in questoes or []
            if curadoria.disciplina_canonica(
                _campo(q, "subject") or _campo(q, "disciplina") or "")
            == alvo]


def montar_sessao_filtrada(questoes: list, disciplina: str,
                           tamanho: int = 0) -> dict:
    """Sessão de UMA disciplina, deduplicada, com a falta explícita.

    tamanho=0 (ou maior que o acervo da disciplina) devolve tudo que
    existe dela. Se faltar questão, `faltam` diz quantas e
    `completado_com` fica vazio de propósito: sessão filtrada não é
    completada com outra disciplina sem o aluno pedir e ver o aviso.
    Quem chama numa rota de lista pode devolver só ["questoes"] (a
    sessão sai mais curta, nunca misturada); quem tem tela para aviso
    usa `faltam`."""
    da_disciplina = deduplicar_questoes(
        filtrar_disciplina(questoes, disciplina))
    pedidas = int(tamanho or 0)
    selecionadas = da_disciplina[:pedidas] if pedidas > 0 \
        else da_disciplina
    return {
        "questoes": selecionadas,
        "disciplina": curadoria.disciplina_canonica(disciplina),
        "pedidas": pedidas or len(da_disciplina),
        "entregues": len(selecionadas),
        "disponiveis": len(da_disciplina),
        "faltam": max(0, pedidas - len(selecionadas)) if pedidas else 0,
        "completado_com": {},
    }


def deduplicar_resultados_busca(resultados: list) -> list:
    """Busca global: mesma questão (id repetido ou enunciado/trecho
    normalizado igual, ex.: cópia pessoal + cópia da base) aparece uma
    vez só. Aceita dicts {id, trecho|statement} ou objetos Question."""
    return deduplicar_questoes(resultados)
