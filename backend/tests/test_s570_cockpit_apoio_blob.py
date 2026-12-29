"""S-570: apoio legado fora de tipo (BLOB de coluna antiga sem
tipo forte) derrubava as leituras do cockpit: questao com
statement BLOB estourava busca global/indice no
corrigir_disciplina, destaque com scope BLOB estourava o detalhe
do topico no re.match, e anotacao/mapa/nota/grifo BLOB saiam
crus e derrubavam o JSON. S-547 cobriu o card de revisao e o
registrar_erro — busca/indice/detalhe/Hoje ficaram.

Nao-texto vale vazio so naquele campo (padrao S-547), sem apagar
questao/anotacao/mapa/nota/grifo; o que e texto segue casando e
aparecendo igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s570-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, Base, DestaqueTexto, ItemRevisao,  # noqa: E402
                        LegalText, MapaMental, NotaTopico, Question)
from app.services import cockpit as cock  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
DONO = "user:570"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Art. 5", statement="Questao constitucional?",
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 answer_verified=True, legal_basis="CF art. 5")
    db.add(q)
    db.commit()
    db.add(Attempt(owner_id=DONO, question_id=q.id, is_correct=False,
                   created_at=AGORA))
    db.add(DestaqueTexto(owner_id=DONO, client_id="c570", grupo="g570",
                         scope=f"q:{q.id}:enunciado",
                         rotulo="Direito Constitucional",
                         texto="trecho constitucional", nota="nota"))
    db.add(MapaMental(owner_id=DONO, titulo="Mapa constitucional",
                      disciplina="Direito Constitucional",
                      nome_original="mapa.png", sha256="s570",
                      dados=b"x"))
    db.add(NotaTopico(owner_id=DONO, disciplina="Direito Constitucional",
                      topico="Art. 5", texto="minha nota"))
    db.add(ItemRevisao(owner_id=DONO, tipo="grifo", ref="g570",
                       titulo="Grifo", disciplina="Direito Constitucional",
                       topico="Art. 5", etapa=0,
                       vencimento=AGORA - timedelta(days=1),
                       concluido=False))
    db.add(LegalText(owner_id="local-dev", key="l9784",
                     content="texto da lei", fetched_at=AGORA))
    # nota legada de outro topico, com disciplina/topico BLOB
    db.add(NotaTopico(owner_id=DONO, disciplina="Portugues",
                      topico="Crase", texto="outra"))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET statement = X'4142',"
            " legal_basis = X'4142' WHERE id = :q"), {"q": q.id})
        conn.execute(text(
            "UPDATE destaques_texto SET scope = X'4142',"
            " texto = X'4142', nota = X'4142', client_id = X'4142',"
            " grupo = X'4142', cor = X'4142'"))
        conn.execute(text(
            "UPDATE mapas_mentais SET titulo = X'4142'"))
        conn.execute(text(
            "UPDATE notas_topico SET texto = X'4142'"
            " WHERE topico = 'Art. 5'"))
        conn.execute(text(
            "UPDATE notas_topico SET disciplina = X'4142',"
            " topico = X'4142' WHERE topico = 'Crase'"))
        conn.execute(text(
            "UPDATE itens_revisao SET disciplina = X'4142',"
            " topico = X'4142'"))
        conn.execute(text(
            "UPDATE legal_texts SET content = X'4142'"))
    db.expire_all()
    return db, q.id


def test_busca_e_indice_com_apoio_blob():
    db, qid = _db()
    busca = cock.busca(db, DONO, "constitucional")
    json.dumps(busca, allow_nan=False)
    assert [q["id"] for q in busca["questoes"]] == [qid], busca
    assert busca["questoes"][0]["trecho"] == "", busca
    assert busca["anotacoes"][0]["texto"] == "", busca
    assert busca["anotacoes"][0]["rotulo"] == \
        "Direito Constitucional", busca
    assert busca["mapas"][0]["titulo"] == "mapa.png", busca
    indice = cock.indice_busca(db, DONO)
    json.dumps(indice, allow_nan=False)
    assert indice["questoes"][0]["trecho"] == "", indice
    assert indice["anotacoes"][0]["client_id"] == "", indice
    assert indice["mapas"][0]["titulo"] == "mapa.png", indice


def test_detalhe_hoje_e_nota_com_apoio_blob():
    db, qid = _db()
    detalhe = cock.detalhe_topico(
        db, DONO, "Direito Constitucional", "Art. 5", AGORA)
    json.dumps(detalhe, allow_nan=False)
    assert detalhe["erros_recentes"][0]["statement"] == "", detalhe
    assert detalhe["erros_recentes"][0]["legal_basis"] == "", detalhe
    assert detalhe["anotacoes"][0]["texto"] == "", detalhe
    assert detalhe["mapas"][0]["titulo"] == "mapa.png", detalhe
    assert detalhe["nota"] == "", detalhe
    hoje = cock.hoje(db, DONO, AGORA)
    json.dumps(hoje, allow_nan=False)
    grifos = [i for i in hoje["itens"] if i["tipo"] == "grifos"]
    assert grifos and grifos[0]["disciplina"] == "", hoje
    assert hoje["indicadores"]["revisoes_hoje"] >= 1, hoje
    # nota legada BLOB de outro topico nao derruba salvar nota nova
    out = cock.salvar_nota(db, DONO, "Direito Administrativo",
                           "Atos administrativos", "nota nova", AGORA)
    assert out["ok"] is True, out


if __name__ == "__main__":
    test_busca_e_indice_com_apoio_blob()
    test_detalhe_hoje_e_nota_com_apoio_blob()
    print("S-570 OK")
