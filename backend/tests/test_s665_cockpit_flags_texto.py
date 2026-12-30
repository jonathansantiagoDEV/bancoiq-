"""S-665: flags legadas em texto no cockpit (topicos/detalhe/Hoje/
busca/indice): needs_review/arquivada='true' nao casavam o
isnot(True) e questao em curadoria/arquivada contava no topico,
vazava na busca/indice e a tentativa nela entrava nos
indicadores; is_correct='false' nao casava is_(True)/is_(False)
mas o bool() cru lia acerto (ultima/Hoje) e o erro sumia do
detalhe; RevisaoEspacada.concluida='false' lia True no ORM
(revisao ativa contava concluida) e ItemRevisao.concluido em
texto ressuscitava grifo concluido / travava card ativo.
S-641..S-644/653/654 sanearam lista/stats/banco/offline; o
cockpit ficou.

So afirmativa explicita (true/1/sim pelo CAST) liga
curadoria/arquivada/concluida/concluido/acerto; negativa
explicita e erro; lixo nao inventa acerto.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s665-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, Base, ItemRevisao, Question,  # noqa: E402
                        RevisaoEspacada)
from app.services import cockpit  # noqa: E402

DONO = "user:665"
AGORA = datetime(2026, 12, 30, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Em curadoria marcador665?",
                      "Arquivada marcador665?", "Boa marcador665?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
        db.add(Attempt(owner_id=DONO, question_id=q.id,
                       is_correct=True, selected_option="A",
                       elapsed_seconds=10, created_at=AGORA))
    db.add(RevisaoEspacada(owner_id=DONO, question_id=ids[2], etapa=0,
                           vencimento=AGORA - timedelta(days=1),
                           concluida=False, criado_em=AGORA,
                           atualizado_em=AGORA))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada=' sim '"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[2]})
        conn.execute(text("UPDATE attempts SET is_correct='false'"
                          " WHERE question_id=:i"), {"i": ids[2]})
        conn.execute(text("UPDATE revisao_espacada SET"
                          " concluida='false' WHERE question_id=:i"),
                     {"i": ids[2]})
    db.expire_all()
    return db, engine, ids


def _itens(db, engine, disciplina, topico, boa_id):
    itens = {}
    for chave, tipo, ref, disc, top in (
            ("grifo_concluido", "grifo", "g665a", disciplina, topico),
            ("grifo_ativo", "grifo", "g665b", disciplina, topico),
            ("erro_ativo", "erro", str(boa_id), "Outra", "Outro")):
        item = ItemRevisao(owner_id=DONO, tipo=tipo, ref=ref,
                           titulo=chave, disciplina=disc, topico=top,
                           etapa=0, vencimento=AGORA - timedelta(days=1),
                           concluido=False, criado_em=AGORA,
                           atualizado_em=AGORA)
        db.add(item)
        db.flush()
        itens[chave] = item.id
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE itens_revisao SET concluido='true'"
                          " WHERE id=:i"), {"i": itens["grifo_concluido"]})
        conn.execute(text("UPDATE itens_revisao SET concluido='false'"
                          " WHERE id IN (:a, :b)"),
                     {"a": itens["grifo_ativo"],
                      "b": itens["erro_ativo"]})
    db.expire_all()
    return itens


def test_cockpit_flags_texto():
    db, engine, ids = _db()
    dados = cockpit._dados_topicos(db, DONO, AGORA, preset="")
    assert len(dados) == 1, dados
    (disciplina, topico), t = next(iter(dados.items()))
    assert t["questoes"] == 1 and t["question_ids"] == [ids[2]], t
    assert (t["tentativas"], t["acertos"], t["erros"]) == (1, 0, 1), t
    assert t["revisao_ativas"] == 1 and t["revisao_vencidas"] == 1, t
    assert t["revisao_concluidas"] == 0, t

    busca = cockpit.busca(db, DONO, "marcador665", preset="")
    assert [q["id"] for q in busca["questoes"]] == [ids[2]], busca
    cockpit._INDICE_CACHE.clear()
    indice = cockpit.indice_busca(db, DONO, preset="")
    assert [q["id"] for q in indice["questoes"]] == [ids[2]], indice

    itens = _itens(db, engine, disciplina, topico, ids[2])
    detalhe = cockpit.detalhe_topico(db, DONO, disciplina, topico,
                                     agora=AGORA, preset="")
    assert detalhe["erros_ids"] == [ids[2]], detalhe
    assert [e["question_id"] for e in detalhe["erros_recentes"]] == [
        ids[2]], detalhe
    assert [(i["id"], i["concluido"])
            for i in detalhe["itens_revisao"]] == [
        (itens["grifo_ativo"], False)], detalhe

    hoje = cockpit.hoje(db, DONO, agora=AGORA, preset="")
    assert hoje["indicadores"]["tentativas"] == 1, hoje
    assert hoje["indicadores"]["acerto_pct"] == 0, hoje
    grifos = [i for i in hoje["itens"] if i["tipo"] == "grifos"]
    assert len(grifos) == 1, hoje
    assert [i["id"] for i in grifos[0]["acao"]["itens"]] == [
        itens["grifo_ativo"]], grifos

    # card ativo em texto avanca (nao trava como concluido)
    cockpit.registrar_acerto(db, DONO, ids[2], agora=AGORA)
    db.commit()
    card = db.get(ItemRevisao, itens["erro_ativo"])
    assert card.etapa == 1, card.etapa
    out = cockpit.concluir_item(db, DONO, itens["grifo_ativo"],
                                agora=AGORA)
    assert out["etapa"] == 1 and out["concluido"] is False, out


if __name__ == "__main__":
    test_cockpit_flags_texto()
    print("S-665 OK")
