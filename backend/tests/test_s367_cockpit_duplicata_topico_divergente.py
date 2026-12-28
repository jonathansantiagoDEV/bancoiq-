"""S-367: duplicata pessoal+base com disciplina/tópico
gravados divergentes criava tópico fantasma (0 questões) no cockpit e a
tentativa na cópia duplicada contava no tópico errado; no detalhe do
tópico canônico o erro na cópia sumia (questão aparecia como nova).
S-343 deduplicou a contagem, mas o setdefault do tópico vinha antes do
dedupe e questao_topico apontava para a chave da cópia."""
import os, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Attempt, BancoUsuario, Base, Question, RevisaoEspacada
from app.services import cockpit

AGORA = datetime(2026, 12, 28, 12, 0, 0)


def _db():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    comum = dict(fonte="oficial_fcc", exam_board="FCC", year=2023,
                 nivel="medio", needs_review=False, arquivada=False,
                 correct_option="A", option_a="certa", option_b="errada")
    pessoal = Question(owner_id="user:1", subject="Direito Constitucional",
                       topic="Direitos fundamentais",
                       statement="Qual o prazo da LAI?", **comum)
    # mesma questão na base, mas com disciplina/tópico gravados de outra
    # matéria (contaminação antiga de importação, sem prefixo no texto)
    base_dup = Question(owner_id="local-dev", subject="Direito Administrativo",
                        topic="Atos administrativos",
                        statement="qual o prazo da lai", **comum)
    db.add_all([pessoal, base_dup]); db.flush()
    # errou na cópia da base
    db.add(Attempt(owner_id="user:1", question_id=base_dup.id,
                   selected_option="B", is_correct=False,
                   created_at=AGORA - timedelta(days=1)))
    db.add(RevisaoEspacada(owner_id="user:1", question_id=base_dup.id,
                           etapa=0, vencimento=AGORA - timedelta(hours=1),
                           erros=1, concluida=False))
    db.commit()
    return db, pessoal.id, base_dup.id


def test_sem_topico_fantasma_e_tentativa_no_topico_canonico():
    db, pessoal_id, _ = _db()
    dados = cockpit.listar_topicos(db, "user:1", agora=AGORA)
    assert dados["resumo"]["total_questoes"] == 1, dados["resumo"]
    assert [d["disciplina"] for d in dados["disciplinas"]] == [
        "Direito Constitucional"], dados["disciplinas"]
    assert len(dados["topicos"]) == 1, dados["topicos"]
    topico = dados["topicos"][0]
    assert topico["questoes"] == 1, topico
    assert topico["tentativas"] == 1 and topico["erros"] == 1, topico
    assert topico["respondidas"] == 1, topico
    assert topico["revisao_vencidas"] == 1, topico


def test_detalhe_ve_erro_feito_na_copia_duplicada():
    db, pessoal_id, _ = _db()
    det = cockpit.detalhe_topico(db, "user:1", "Direito Constitucional",
                                 "Direitos fundamentais", agora=AGORA)
    assert det is not None
    assert det["erros_ids"] == [pessoal_id], det["erros_ids"]
    assert det["sessao_ids"][0] == pessoal_id, det["sessao_ids"]
    assert [e["question_id"] for e in det["erros_recentes"]] == [pessoal_id], \
        det["erros_recentes"]


if __name__ == "__main__":
    test_sem_topico_fantasma_e_tentativa_no_topico_canonico()
    test_detalhe_ve_erro_feito_na_copia_duplicada()
    print("OK")
