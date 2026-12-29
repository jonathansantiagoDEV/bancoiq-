"""S-535: dado legado fora de tipo derrubava o saneamento
inteiro: correct_option/opcao nao-texto (int/BLOB) fazia
.strip() cru em _gabarito_valido (AttributeError), explanation
nao-texto estourava o len() de _melhor, review_reasons BLOB
estourava o `in` de revalidar e etapa/erros em texto ("abc")
estouravam a comparacao/soma de transferir_historico ao fundir
duplicata. S-192 cobriu gabarito invalido em texto ("F") e
S-522 o nao-texto no simulado — o saneamento ficou.

Nao-texto vale ausente/vazio (nunca gabarito inventado); etapa/
erros em texto numerico valem como numero, lixo vale 0, sem
apagar historico. Questao boa segue igual.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s535-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, RevisaoEspacada  # noqa: E402
from app.services import saneamento  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _questao(**kw):
    base = dict(id=1, owner_id="user:535",
                subject="Direito Constitucional", topic="Art. 5",
                statement="Enunciado?", option_a="A", option_b="B",
                option_c="C", option_d="D", option_e="E",
                correct_option="A", explanation="Comentario.")
    base.update(kw)
    return Question(**base)


def test_gabarito_e_melhor_nao_texto_degradam():
    assert saneamento._gabarito_valido(_questao()) == "A"
    assert saneamento._gabarito_valido(_questao(correct_option=123)) == ""
    assert saneamento._gabarito_valido(_questao(correct_option=b"A")) == ""
    assert saneamento._gabarito_valido(_questao(option_a=123)) == ""
    assert saneamento._gabarito_valido(_questao(option_a=b"texto")) == ""
    suja = _questao(id=2, explanation=123)
    boa = _questao(id=3, explanation="Comentario completo.")
    assert saneamento._melhor([suja, boa]).id == 3


def test_revalidar_review_reasons_blob():
    q = _questao(review_reasons=b"motivo antigo")
    saneamento.revalidar([q])
    assert isinstance(q.review_reasons, str), q.review_reasons


def test_transferir_historico_etapa_erros_texto():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Copia que sai?", "Copia que fica?"):
        q = _questao(id=None, statement=enunciado)
        db.add(q)
        db.commit()
        ids.append(q.id)
    sai, fica = ids
    for qid, etapa, erros in ((sai, 2, 0), (fica, 0, 3)):
        db.add(RevisaoEspacada(
            owner_id="user:535", question_id=qid, etapa=etapa,
            vencimento=AGORA + timedelta(days=7),
            acertos_seguidos=1, erros=erros, concluida=False))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET erros = 'abc'"
            " WHERE question_id = :q"), {"q": sai})
        conn.execute(text(
            "UPDATE revisao_espacada SET etapa = 'xyz'"
            " WHERE question_id = :q"), {"q": fica})
    db.expire_all()
    saneamento.transferir_historico(db, [sai], fica)
    db.commit()
    linhas = db.query(RevisaoEspacada).all()
    assert len(linhas) == 1, linhas
    # etapa maior (2, da copia que sai) vence a lixo (0); erros
    # somam com lixo valendo 0: 3 + 0, historico preservado
    assert linhas[0].question_id == fica, linhas[0].question_id
    assert linhas[0].etapa == 2, linhas[0].etapa
    assert linhas[0].erros == 3, linhas[0].erros


if __name__ == "__main__":
    test_gabarito_e_melhor_nao_texto_degradam()
    test_revalidar_review_reasons_blob()
    test_transferir_historico_etapa_erros_texto()
    print("S-535 OK")
