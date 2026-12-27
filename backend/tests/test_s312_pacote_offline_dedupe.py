"""S-312: pacote offline ia com a copia pessoal + a copia da base da
mesma questao (mesmo enunciado, donos aluno:x e local-dev) duas
vezes; o total divergia do banco.status (S-289), que ja deduplica.

Correcao: dedupe por banco.chave_enunciado(statement) no laco de
montar_pacote, mesma chave da sessao/busca/status e mesma ordem
(order_by id asc, fica a primeira copia — igual sessao em main e
busca/indice; o simulado e o unico que reordena por fonte).
Enunciado sem chave (so pontuacao) nao deduplica; duplicada nao
conta no teto nem em excluidas_invalidas.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import BancoUsuario, Base, Question
from app.services import banco, offline


def _q(owner, statement, **kw):
    base = dict(owner_id=owner, subject="Direito Constitucional",
                topic="Fundamentais", nivel="medio", statement=statement,
                option_a="certa", option_b="b", option_c="c",
                option_d="d", option_e="e", correct_option="A",
                answer_verified=True)
    base.update(kw)
    return Question(**base)


def _db(questoes):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add_all(questoes)
    db.commit()
    return db


def test_pacote_nao_duplica_copia_pessoal_e_da_base():
    qs = [
        _q("aluno:x", "Qual o prazo da LAI?"),
        _q("local-dev", "qual o prazo da lai"),  # mesma chave normalizada
        _q("local-dev", "Outra questao valida?"),
        # sem chave (so pontuacao): nao da para afirmar que e a mesma
        _q("aluno:x", "???"),
        _q("local-dev", "!!!"),
        # copia invalida primeiro nao pode barrar a valida gemea:
        # dedupe so marca quem entrou no pacote
        _q("aluno:x", "Questao gemea valida depois?", correct_option="F"),
        _q("local-dev", "Questao gemea valida depois?"),
    ]
    db = _db(qs)
    pacote = offline.montar_pacote(db, ["aluno:x", "local-dev"])
    ids = [q["id"] for q in pacote["questoes"]]
    # fica a primeira copia por id (a pessoal, id menor), ordem id asc
    assert ids == [qs[0].id, qs[2].id, qs[3].id, qs[4].id, qs[6].id], ids
    assert pacote["total"] == 5, pacote["total"]
    assert pacote["excluidas_invalidas"] == 1, pacote["excluidas_invalidas"]
    print("test_pacote_nao_duplica_copia_pessoal_e_da_base OK")


def test_total_pacote_bate_com_status_s289():
    qs = [
        _q("user:1", "Qual o prazo da LAI?"),
        _q("local-dev", "qual o prazo da lai"),
        _q("local-dev", "Outra questao valida?"),
    ]
    db = _db(qs)
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    db.commit()
    pacote = offline.montar_pacote(db, ["user:1", "local-dev"])
    assert pacote["total"] == banco.status(db, "user:1")["total"] == 2, pacote
    print("test_total_pacote_bate_com_status_s289 OK")


def test_duplicada_nao_conta_no_teto():
    qs = [
        _q("aluno:x", "Qual o prazo da LAI?"),
        _q("local-dev", "qual o prazo da lai"),
        _q("local-dev", "Outra questao valida?"),
    ]
    db = _db(qs)
    teto = offline.MAX_QUESTOES_PACOTE
    offline.MAX_QUESTOES_PACOTE = 2
    try:
        pacote = offline.montar_pacote(db, ["aluno:x", "local-dev"])
    finally:
        offline.MAX_QUESTOES_PACOTE = teto
    assert pacote["total"] == 2, pacote["total"]
    print("test_duplicada_nao_conta_no_teto OK")


if __name__ == "__main__":
    test_pacote_nao_duplica_copia_pessoal_e_da_base()
    test_total_pacote_bate_com_status_s289()
    test_duplicada_nao_conta_no_teto()
