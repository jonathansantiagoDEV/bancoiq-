"""S-264: Hoje duplicava Portugues (cronograma 50min + manutencao
30min do mesmo topico quando a materia do dia era Portugues) e grifo
vencido de disciplina fora do edital (Previdenciario no preset
dpe-pb) entrava no item "Revisar grifos" e em revisoes_hoje, sem o
filtro que a fila de revisao ja aplica."""
import os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import ItemRevisao, Question
from app.services import cockpit

T0 = datetime(2026, 12, 26, 15, 0)
DONO = "aluno:teste"


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    return sessionmaker(bind=e)()


def _questao(db, disciplina, topico, n):
    db.add(Question(
        owner_id=DONO, subject=disciplina, topic=topico,
        statement=f"Questao numero {n} com enunciado longo o bastante",
        option_a="a", option_b="b", option_c="c", option_d="d",
        option_e="e", correct_option="A"))


def _grifo(db, ref, disciplina, dias_atras=1):
    db.add(ItemRevisao(
        owner_id=DONO, tipo="grifo", ref=ref, titulo=f"Grifo {ref}",
        disciplina=disciplina, topico="Topico do grifo", etapa=0,
        vencimento=T0 - timedelta(days=dias_atras), concluido=False,
        criado_em=T0, atualizado_em=T0))


def test_portugues_materia_do_dia_nao_duplica():
    db = _db()
    _questao(db, "Língua Portuguesa", "Crase", 1)
    _questao(db, "Língua Portuguesa", "Concordância", 2)
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="dpe-pb",
                       disciplina_do_dia="Língua Portuguesa")
    port = [i for i in out["itens"]
            if i["disciplina"] == "Língua Portuguesa"]
    assert len(port) == 1, out["itens"]
    assert port[0]["tipo"] == "cronograma", port
    assert out["total_estimado"] == 50, out


def test_portugues_manutencao_entra_quando_dia_e_outra_materia():
    db = _db()
    _questao(db, "Língua Portuguesa", "Crase", 1)
    _questao(db, "Direito Constitucional", "Direitos Fundamentais", 2)
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="dpe-pb",
                       disciplina_do_dia="Direito Constitucional")
    tipos = [i["tipo"] for i in out["itens"]]
    assert "cronograma" in tipos and "portugues" in tipos, out["itens"]


def test_grifo_fora_do_edital_fora_do_item_e_da_contagem():
    db = _db()
    _grifo(db, "prev", "Direito Previdenciário", dias_atras=2)
    _grifo(db, "const", "Direito Constitucional", dias_atras=1)
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="dpe-pb")
    grifos = [i for i in out["itens"] if i["tipo"] == "grifos"]
    assert len(grifos) == 1, out["itens"]
    disciplinas = [g["disciplina"] for g in grifos[0]["acao"]["itens"]]
    assert disciplinas == ["Direito Constitucional"], disciplinas
    assert out["indicadores"]["revisoes_hoje"] == 1, out["indicadores"]


def test_grifo_fora_do_edital_conta_sem_preset_dpe():
    db = _db()
    _grifo(db, "prev", "Direito Previdenciário")
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="")
    grifos = [i for i in out["itens"] if i["tipo"] == "grifos"]
    assert len(grifos) == 1, out["itens"]
    assert out["indicadores"]["revisoes_hoje"] == 1, out["indicadores"]


def test_filtro_de_grifo_antes_do_limite_de_dez():
    db = _db()
    # Previdenciario vencido ha mais tempo: com limit(10) antes do
    # filtro, ele ocupava vaga e o 10o grifo valido ficava de fora.
    _grifo(db, "prev", "Direito Previdenciário", dias_atras=30)
    for n in range(11):
        _grifo(db, f"const{n}", "Direito Constitucional",
               dias_atras=11 - n)
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="dpe-pb")
    grifos = [i for i in out["itens"] if i["tipo"] == "grifos"]
    assert len(grifos) == 1, out["itens"]
    itens = grifos[0]["acao"]["itens"]
    assert len(itens) == 10, itens
    assert all(g["disciplina"] == "Direito Constitucional"
               for g in itens), itens
    # Contagem e o total vencido do edital, nao o teto do item.
    assert out["indicadores"]["revisoes_hoje"] == 11, out["indicadores"]


if __name__ == "__main__":
    test_portugues_materia_do_dia_nao_duplica()
    test_portugues_manutencao_entra_quando_dia_e_outra_materia()
    test_grifo_fora_do_edital_fora_do_item_e_da_contagem()
    test_grifo_fora_do_edital_conta_sem_preset_dpe()
    test_filtro_de_grifo_antes_do_limite_de_dez()
    print("s264 ok")
