"""S-017 degrau 1 (residual): _dados_topicos sem varredura pesada.

Prefixo SQL 400->142 (nome mais longo 45 + separador 3 + topico de
ate 90 + separador 3 + 1 char, senao o strip come o separador), canonica/topico/fora cacheados por par,
tentativas agregadas no SQL por questao, revisao so colunas usadas.
Equivalencia exigida: topico de 90 chars no prefixo manda, 91 cai no
gravado, nome mais longo, fora do edital (S-008), apelido, acertos/
erros/ultima pratica e revisao ativa/vencida/concluida/proxima
(S-011) iguais ao comportamento anterior, com e sem alvo (S-012).
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, Question, RevisaoEspacada
from app.services import cockpit

AGORA = datetime(2026, 12, 23, 12, 0)
T90 = "T" * 90
T91 = "U" * 91


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = [
        # prefixo manda; topico de 90 chars ainda manda
        Question(owner_id="local-dev", subject="Direito Administrativo",
                 topic="Gravado",
                 statement=f"Direito Constitucional - {T90} - texto"),
        # topico de 91 chars: cai no topico gravado, disciplina manda
        Question(owner_id="local-dev", subject="Direito Administrativo",
                 topic="Gravado91",
                 statement=f"Direito Constitucional - {T91} - texto"),
        # nome mais longo do edital (45) + topico de 90
        Question(owner_id="local-dev", subject="Direito Administrativo",
                 topic="Gravado",
                 statement="Administração Pública Aplicada às "
                           f"Defensorias - {T90} - texto"),
        # fora do edital pelo prefixo (S-008)
        Question(owner_id="local-dev", subject="Direito Administrativo",
                 topic="Benefícios",
                 statement="Direito Previdenciario - Benefícios - texto"),
        # apelido de subject, sem prefixo
        Question(owner_id="local-dev", subject="Português", topic="Crase",
                 statement="Assinale a correta"),
        # mesma disciplina/topico repetidos (cache) + excluidas
        Question(owner_id="local-dev", subject="Português", topic="Crase",
                 statement="Outra questao"),
        Question(owner_id="local-dev", subject="Português", topic="Crase",
                 statement="x", needs_review=True),
    ]
    db.add_all(qs)
    db.flush()
    db.add_all([
        Attempt(owner_id="local-dev", question_id=qs[4].id,
                is_correct=True, created_at=AGORA - timedelta(days=2)),
        Attempt(owner_id="local-dev", question_id=qs[4].id,
                is_correct=False, created_at=AGORA - timedelta(days=1)),
        Attempt(owner_id="local-dev", question_id=qs[4].id,
                is_correct=None, created_at=AGORA),  # fora da conta
        Attempt(owner_id="local-dev", question_id=qs[5].id,
                is_correct=True, created_at=AGORA - timedelta(days=5)),
        Attempt(owner_id="outro", question_id=qs[4].id,
                is_correct=True, created_at=AGORA),
        RevisaoEspacada(owner_id="local-dev", question_id=qs[4].id,
                        vencimento=AGORA - timedelta(days=1),
                        concluida=False),
        RevisaoEspacada(owner_id="local-dev", question_id=qs[5].id,
                        vencimento=AGORA + timedelta(days=3),
                        concluida=False),
        RevisaoEspacada(owner_id="local-dev", question_id=qs[0].id,
                        vencimento=AGORA - timedelta(days=9),
                        concluida=True),
    ])
    db.commit()
    return db, qs


def test_equivalencia_preset_dpe():
    db, qs = _db()
    r = cockpit._dados_topicos(db, "local-dev", AGORA, "dpe-pb")
    assert ("Direito Previdenciário", "Benefícios") not in r, r.keys()
    assert r[("Direito Constitucional", T90)]["questoes"] == 1
    assert r[("Direito Constitucional", "Gravado91")]["questoes"] == 1
    longa = ("Administração Pública Aplicada às Defensorias", T90)
    assert r[longa]["questoes"] == 1
    crase = r[("Língua Portuguesa", "Crase")]
    assert crase["questoes"] == 2 and crase["tentativas"] == 3
    assert crase["acertos"] == 2 and crase["erros"] == 1
    assert crase["respondidas"] == {qs[4].id, qs[5].id}
    assert crase["ultima_pratica"] == AGORA - timedelta(days=1)
    assert crase["revisao_ativas"] == 2 and crase["revisao_vencidas"] == 1
    assert crase["proxima_revisao"] == AGORA + timedelta(days=3)
    assert r[("Direito Constitucional", T90)]["revisao_concluidas"] == 1


def test_sem_preset_e_alvo():
    db, _ = _db()
    r = cockpit._dados_topicos(db, "local-dev", AGORA, None)
    assert r[("Direito Previdenciário", "Benefícios")]["questoes"] == 1
    alvo = cockpit._dados_topicos(
        db, "local-dev", AGORA, "dpe-pb",
        alvo=("Língua Portuguesa", "Crase"))
    assert list(alvo) == [("Língua Portuguesa", "Crase")]
    assert alvo[("Língua Portuguesa", "Crase")]["tentativas"] == 3


if __name__ == "__main__":
    test_equivalencia_preset_dpe()
    test_sem_preset_e_alvo()
    print("PASS test_s017b_dados_topicos_sql")
