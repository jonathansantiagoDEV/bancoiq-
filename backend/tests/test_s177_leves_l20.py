"""S-177 leve L20 (reauditoria 2026-12-24): contagem/ordem/forma.

revisao.fila: "concluidas" contava toda linha concluida do dono,
inclusive questao arquivada, em curadoria e fora do edital no preset
DPE-PB — enquanto vencidas/total_fila excluem essas questoes. Os
numeros da mesma tela divergiam (mesma classe do L9/S-173).

offline.sincronizar: ordenava o lote pela STRING de respondido_em.
Com fusos diferentes ("10:00-03:00" = 13:00Z depois de "12:00Z") a
sequencia aplicada na revisao espacada saia trocada, embora a
docstring diga que a ordem importa. Ordenar pelo instante parseado
(_quando), estavel para empate/sem data.

normalize: o comentario promete bullets "- (A) ..." mas a regex nao
incluia o hifen, entao "- A) texto" nao virava alternativa; e o
negrito "**C) texto**" deixava o "**" final grudado no texto.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, Question, RevisaoEspacada
from app.services import offline, revisao
from app.services.normalize import normalize_text

AGORA = datetime(2026, 12, 24, 12, 0, 0)


def _db_concluidas():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = [
        # concluida normal, dentro do edital
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", option_a="certa", nivel="medio",
                 statement="Questao comum concluida"),
        # concluida mas arquivada: fora da fila exibida
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", option_a="certa", nivel="medio",
                 arquivada=True, statement="Questao arquivada concluida"),
        # concluida mas em curadoria: fora da fila exibida
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", option_a="certa", nivel="medio",
                 needs_review=True, statement="Questao curadoria concluida"),
        # concluida fora do edital pelo prefixo efetivo
        Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", option_a="certa", nivel="medio",
                 statement="Direito Previdenciário - Benefícios - "
                           "questao concluida fora do edital"),
    ]
    db.add_all(qs)
    db.flush()
    for q in qs:
        db.add(RevisaoEspacada(owner_id="dono", question_id=q.id, etapa=3,
                               vencimento=AGORA - timedelta(days=1),
                               erros=1, acertos_seguidos=4, concluida=True))
        db.add(Attempt(owner_id="dono", question_id=q.id,
                       selected_option="A", is_correct=True,
                       created_at=AGORA - timedelta(days=2)))
    db.commit()
    return db


def test_concluidas_mesmos_filtros_da_fila():
    db = _db_concluidas()
    fila = revisao.fila(db, "dono", agora=AGORA, preset="dpe-pb")
    # so a comum conta: arquivada/curadoria/fora-do-edital fora,
    # igual a vencidas/total_fila da mesma resposta
    assert fila["concluidas"] == 1, fila
    # sem preset, fora-do-edital volta a contar; arquivada/curadoria nao
    fila2 = revisao.fila(db, "dono", agora=AGORA)
    assert fila2["concluidas"] == 2, fila2
    print("test_concluidas_mesmos_filtros_da_fila OK")


def test_sincronizar_ordena_pelo_instante_nao_pela_string():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(owner_id="dono", subject="Direito Administrativo",
                 topic="Atos", correct_option="A", option_a="certa", answer_verified=True,
                 nivel="medio", statement="Questao para sincronizar")
    db.add(q)
    db.commit()
    # erro as 12:00Z (=09:00-03) e acerto as 10:00-03 (=13:00Z):
    # na ordem real o erro vem primeiro e o acerto, ainda nao vencido
    # (vence em 1 dia), nao avanca a etapa. Na ordem da string o
    # acerto viria primeiro (sem fila, ignorado) e o erro depois —
    # mesmo estado final aqui, entao o sinal e a ordem dos resultados.
    lote = [
        {"client_id": "acerto0001", "question_id": q.id,
         "selected_option": "A",
         "respondido_em": "2026-12-24T10:00:00-03:00"},
        {"client_id": "erro000001", "question_id": q.id,
         "selected_option": "B",
         "respondido_em": "2026-12-24T12:00:00Z"},
    ]
    out = offline.sincronizar(db, "dono", lote)
    ordem = [r["client_id"] for r in out["resultados"]]
    assert ordem == ["erro000001", "acerto0001"], ordem
    assert out["sincronizadas"] == 2, out
    print("test_sincronizar_ordena_pelo_instante_nao_pela_string OK")


def test_normalize_bullet_hifen_e_negrito_fechado():
    texto = "- A) primeira opcao\n- B) segunda opcao\n- C) terceira opcao"
    assert normalize_text(texto) == (
        "A) primeira opcao\nB) segunda opcao\nC) terceira opcao"), \
        normalize_text(texto)
    assert normalize_text("**C) texto certo**") == "C) ✓ texto certo", \
        normalize_text("**C) texto certo**")
    # hifen de frase comum nao vira alternativa
    assert normalize_text("- Lei seca oficial") == "- Lei seca oficial"
    print("test_normalize_bullet_hifen_e_negrito_fechado OK")


if __name__ == "__main__":
    test_concluidas_mesmos_filtros_da_fila()
    test_sincronizar_ordena_pelo_instante_nao_pela_string()
    test_normalize_bullet_hifen_e_negrito_fechado()
