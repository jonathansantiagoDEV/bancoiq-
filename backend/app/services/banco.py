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
from sqlalchemy.orm import Session
from ..models import Attempt, BancoUsuario, Question, User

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


def base_ativada(db: Session, dono: str) -> bool:
    linha = db.get(BancoUsuario, dono)
    if linha is not None:
        return bool(linha.base_ativada)
    # Visitante de antes desta versão, com progresso real neste aparelho:
    # o banco que ele já usava continua visível (nada some debaixo dele).
    if dono.startswith("aluno:") and db.query(Attempt.id).filter(
            Attempt.owner_id == dono).first() is not None:
        db.add(BancoUsuario(owner_id=dono, base_ativada=True,
                            ativado_em=datetime.utcnow()))
        db.commit()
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


def ativar_base(db: Session, dono: str) -> dict:
    linha = db.get(BancoUsuario, dono)
    if linha is None:
        linha = BancoUsuario(owner_id=dono)
        db.add(linha)
    linha.base_ativada = True
    linha.ativado_em = datetime.utcnow()
    db.commit()
    return status(db, dono)


def status(db: Session, dono: str) -> dict:
    from sqlalchemy import func
    pessoal = (db.query(func.count(Question.id))
               .filter(Question.owner_id == dono,
                       Question.needs_review.isnot(True)).scalar() or 0)
    base = (db.query(func.count(Question.id))
            .filter(Question.owner_id == OWNER_BASE,
                    Question.needs_review.isnot(True)).scalar() or 0)
    ativada = base_ativada(db, dono)
    return {"base_ativada": ativada, "questoes_pessoais": pessoal,
            "questoes_base": base,
            "total": pessoal + (base if ativada else 0)}
