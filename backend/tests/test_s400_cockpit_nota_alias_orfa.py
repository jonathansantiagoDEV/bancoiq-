"""S-400: nota do topico salva com apelido ficava orfa.

detalhe_topico canonicaliza disciplina/topico antes de buscar a
nota ("Portugues" -> "Lingua Portuguesa"), mas salvar_nota gravava
o rotulo cru recebido: PUT /cockpit/nota com apelido/caixa/espaco
diferente respondia ok e a nota nunca aparecia no detalhe (e cada
grafia criava uma nota separada). Registrar erro ja canonicalizava
(S-319); a nota era a unica escrita do cockpit sem canonicalizar.
Nota legada ja gravada no apelido e reaproveitada na proxima
salvada, nao duplicada nem apagada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s400.db")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, NotaTopico, Question  # noqa: E402
from app.services import cockpit  # noqa: E402


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    db.add(Question(owner_id="user:1", subject="Língua Portuguesa",
                    topic="Crase", statement="Questao de crase?",
                    option_a="a", correct_option="A"))
    db.commit()
    return db


def test_nota_com_apelido_aparece_no_detalhe_canonico():
    db = _db()
    cockpit.salvar_nota(db, "user:1", "Português", "Crase",
                        "regra da crase")
    detalhe = cockpit.detalhe_topico(db, "user:1",
                                      "Língua Portuguesa", "Crase")
    assert detalhe is not None
    assert detalhe["nota"] == "regra da crase", detalhe["nota"]
    notas = db.query(NotaTopico).all()
    assert len(notas) == 1, [(n.disciplina, n.topico) for n in notas]
    assert notas[0].disciplina == "Língua Portuguesa", notas[0].disciplina


def test_grafias_diferentes_sao_a_mesma_nota():
    db = _db()
    cockpit.salvar_nota(db, "user:1", "Língua Portuguesa", "Crase", "v1")
    cockpit.salvar_nota(db, "user:1", "  portugues ", "Crase", "v2")
    notas = db.query(NotaTopico).filter_by(owner_id="user:1").all()
    assert len(notas) == 1, [(n.disciplina, n.texto) for n in notas]
    assert notas[0].texto == "v2", notas[0].texto


def test_nota_legada_no_apelido_e_reaproveitada():
    db = _db()
    db.add(NotaTopico(owner_id="user:1", disciplina="Português",
                      topico="Crase", texto="legada"))
    db.commit()
    cockpit.salvar_nota(db, "user:1", "Língua Portuguesa", "Crase",
                        "atualizada")
    notas = db.query(NotaTopico).filter_by(owner_id="user:1").all()
    assert len(notas) == 1, [(n.disciplina, n.texto) for n in notas]
    assert notas[0].texto == "atualizada", notas[0].texto
    detalhe = cockpit.detalhe_topico(db, "user:1", "Português", "Crase")
    assert detalhe["nota"] == "atualizada", detalhe["nota"]


def test_outra_conta_nao_ve_nem_sobrescreve():
    db = _db()
    cockpit.salvar_nota(db, "user:1", "Português", "Crase", "minha")
    cockpit.salvar_nota(db, "user:2", "Língua Portuguesa", "Crase",
                        "de outro")
    textos = sorted(n.texto for n in db.query(NotaTopico).all())
    assert textos == ["de outro", "minha"], textos


if __name__ == "__main__":
    test_nota_com_apelido_aparece_no_detalhe_canonico()
    test_grafias_diferentes_sao_a_mesma_nota()
    test_nota_legada_no_apelido_e_reaproveitada()
    test_outra_conta_nao_ve_nem_sobrescreve()
    print("S-400 OK")
