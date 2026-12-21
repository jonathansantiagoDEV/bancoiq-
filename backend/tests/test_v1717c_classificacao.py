"""v17.17c: classificação das 'A classificar' com snapshot prévio.

Só SQLite temporário/dados falsos. Roda: python tests/test_v1717c_classificacao.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-v1717c-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402,F401  (sobe tabelas)
from app.models import ClassificacaoBackup, Question  # noqa: E402
from app.services import classificacao  # noqa: E402


def q(subject, topic, statement, explanation=""):
    return Question(owner_id="local-dev", subject=subject, topic=topic,
                    statement=statement, explanation=explanation,
                    option_a="a", option_b="b", option_c="c", option_d="d",
                    correct_option="A", needs_review=False, arquivada=False)


with SessionLocal() as db:
    db.add_all([
        # assunto vazio (tópico = disciplina): regra forte classifica
        q("Direito Administrativo", "Direito Administrativo",
          "Na licitação regida pela Lei nº 14.133/2021, o pregão é modalidade para bens comuns."),
        # incerta: sem palavra-chave inequívoca, continua a classificar
        q("Direito Constitucional", "Direito Constitucional",
          "Assinale a alternativa correta sobre o tema estudado no capítulo."),
        # fora do edital: nunca toca
        q("Direito Previdenciário", "Direito Previdenciário",
          "O benefício previdenciário de aposentadoria por idade exige carência."),
        # tópico real: nunca sobrescreve
        q("Direito do Consumidor", "Cláusulas abusivas",
          "É cláusula abusiva aquela que coloca o consumidor em desvantagem exagerada."),
    ])
    db.commit()
    total_antes = db.query(Question).count()

    rel = classificacao.executar(db, aplicar=True)
    # v17.17j: total = escopo classificável (Previdenciário fora, contado à parte)
    assert rel["total_igual"] and rel["depois"]["total"] == 3, rel
    assert rel["antes"]["total_no_escopo"] == total_antes == 4, rel
    assert rel["antes"]["excluidas_fora_do_edital"] == 1, rel
    assert rel["classificadas"] == 1 and rel["incertas"] == 1, rel
    assert rel["antes"]["a_classificar"] == 2 and rel["depois"]["a_classificar"] == 1, rel

    qs = {x.subject: x for x in db.query(Question).all()}
    assert qs["Direito Administrativo"].topic.startswith("Licitações"), qs
    assert qs["Direito Constitucional"].topic == "Direito Constitucional"
    assert qs["Direito Previdenciário"].topic == "Direito Previdenciário"
    assert qs["Direito do Consumidor"].topic == "Cláusulas abusivas"

    backup = db.query(ClassificacaoBackup).all()
    assert len(backup) == 1 and backup[0].topic_antes == "Direito Administrativo"
    assert backup[0].topic_depois.startswith("Licitações")

    # idempotente: rodar de novo não classifica nem duplica snapshot
    rel2 = classificacao.executar(db, aplicar=True)
    assert rel2["classificadas"] == 0 and db.query(ClassificacaoBackup).count() == 1

    guardado = classificacao.relatorio_guardado(db)
    assert guardado and "amostra" not in guardado

print("test_v1717c_classificacao OK")
