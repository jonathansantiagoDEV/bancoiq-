"""v17.17j P0 classificação: GET público não expõe nem escreve; POST só
admin e só base; regra ampla é sugestão sem gravar; relatório guarda
histórico por rodada; escopo/contagens explícitos.
Só SQLite temporário/dados falsos. Roda: python tests/test_v1717j_classificacao_p0.py
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-v1717j-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"; os.environ["UPLOAD_DIR"] = f"{_tmp}/up"

from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models import ClassificacaoRelatorio, Question
from app.services import classificacao

def q(owner, subject, topic, statement, **kw):
    return Question(owner_id=owner, subject=subject, topic=topic, statement=statement,
                    option_a="a", option_b="b", option_c="c", option_d="d",
                    correct_option="A", needs_review=kw.pop("needs_review", False), arquivada=kw.pop("arquivada", False), **kw)

with SessionLocal() as db:
    db.add_all([
        # regra forte: grava
        q("local-dev", "Direito Administrativo", "Direito Administrativo",
          "Na licitação regida pela Lei nº 14.133/2021, o pregão é modalidade para bens comuns."),
        # regra ampla (só "consumidor/fornecedor/produto"): sugestão, NÃO grava
        q("local-dev", "Direito do Consumidor", "Direito do Consumidor",
          "O consumidor adquiriu um produto do fornecedor em loja física."),
        # incerta de verdade
        q("local-dev", "Direito Constitucional", "Direito Constitucional",
          "Assinale a alternativa correta sobre o tema estudado no capítulo."),
        # conta de aluno: fora do escopo, nunca tocada
        q("user:99", "Direito Administrativo", "Direito Administrativo",
          "Na licitação regida pela Lei nº 14.133/2021, o pregão é modalidade para bens comuns."),
        # arquivada: excluída e contada à parte (escopo da tela x relatório)
        q("local-dev", "Direito Constitucional", "Direito Constitucional",
          "Questão arquivada qualquer sobre o tema.", arquivada=True),
        # fora do edital: intocada e contada à parte
        q("local-dev", "Direito Previdenciário", "Direito Previdenciário",
          "O benefício previdenciário de aposentadoria exige carência."),
    ]); db.commit()

    rel = classificacao.executar(db, aplicar=True)
    assert rel["antes"]["escopo"] == "base compartilhada", rel
    assert rel["antes"]["total"] == 3 and rel["depois"]["total"] == 3, rel
    assert rel["antes"]["excluidas_arquivadas"] == 1, rel
    assert rel["antes"]["excluidas_fora_do_edital"] == 1, rel
    assert rel["classificadas"] == 1 and rel["sugestoes_regra_ampla"] == 1, rel
    assert rel["incertas"] == 2 and rel["depois"]["a_classificar"] == 2, rel
    qs = {(x.owner_id, x.subject): x for x in db.query(Question).all()}
    assert qs[("local-dev", "Direito Administrativo")].topic.startswith("Licitações")
    assert qs[("local-dev", "Direito do Consumidor")].topic == "Direito do Consumidor", "regra ampla gravou!"
    assert qs[("user:99", "Direito Administrativo")].topic == "Direito Administrativo", "tocou conta de aluno!"
    assert db.query(ClassificacaoRelatorio).count() == 1
    guardado = classificacao.relatorio_guardado(db)
    assert guardado and "amostra" not in guardado and "incertas_ids" not in guardado

    # segunda rodada: histórico preservado (2 linhas), nada reclassifica
    rel2 = classificacao.executar(db, aplicar=True)
    assert rel2["classificadas"] == 0
    assert db.query(ClassificacaoRelatorio).count() == 2, "histórico sobrescrito!"

c = TestClient(app)
# GET público: sem login não expõe relatório/IDs e não escreve
antes = None
with SessionLocal() as db: antes = db.query(ClassificacaoRelatorio).count()
r = c.get("/acervo/classificacao")
assert r.status_code in (400, 401, 403), r.status_code
assert "incertas" not in r.text and "amostra" not in r.text, r.text
r = c.get("/acervo/classificacao?aluno=visitante-teste-1")
assert r.status_code == 403, r.text
r = c.post("/acervo/classificacao?aplicar=true&aluno=visitante-teste-1")
assert r.status_code == 403, r.text
with SessionLocal() as db:
    assert db.query(ClassificacaoRelatorio).count() == antes, "GET/POST público escreveu!"

# admin (primeira conta) lê relatório sem IDs; aluno comum não
def registrar(email):
    r = c.post("/auth/registrar", json={"email": email, "senha": "senha-falsa-123",
                                        "nome": "Teste", "aceitou_termos": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
admin, aluno = registrar("dono@exemplo.com"), registrar("aluno@exemplo.com")
r = c.get("/acervo/classificacao", headers=admin)
assert r.status_code == 200 and r.json()["disponivel"] is True, r.text
assert "incertas_ids" not in r.json() and "amostra" not in r.json()
r = c.get("/acervo/classificacao", headers=aluno); assert r.status_code == 403, r.text
r = c.post("/acervo/classificacao?aplicar=false", headers=aluno); assert r.status_code == 403, r.text
r = c.post("/acervo/classificacao?aplicar=false", headers=admin)
assert r.status_code == 200 and r.json()["aplicado"] is False, r.text

print("test_v1717j_classificacao_p0 OK")
