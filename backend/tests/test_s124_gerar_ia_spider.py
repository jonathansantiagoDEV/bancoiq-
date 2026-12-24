"""S-124: gerar questões LAI (429) + Spider gerador na Lei seca.

1. Um lote pede candidatas extras na MESMA chamada: conferência
   reprovar 3 de 8 ainda entrega as 5 pedidas com 2 chamadas.
2. Espera do 429 respeita retryDelay do Gemini (teto honesto).
3. Fila Spider: só admin pede, Spider claim/respond pela API de
   agentes, status honesto, questão validada contra o trecho.
Roda: python tests/test_s124_gerar_ia_spider.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s124-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["ADMIN_EMAILS"] = "jon@exemplo.com"
os.environ["AGENT_KEY_SPIDER"] = "chave-spider-de-teste-s124"

LEI = """Art. 4º Para os efeitos desta Lei, considera-se informação dados processados ou não.
Art. 5º É dever do Estado garantir o direito de acesso à informação, que será franqueada, mediante procedimentos objetivos e ágeis, de forma transparente, clara e em linguagem de fácil compreensão.
Art. 7º O acesso à informação compreende o direito de obter orientação sobre os procedimentos de acesso.
"""


def _q(n, artigo="art. 5º"):
    return {"statement": f"Questão {n} sobre o dever do Estado no acesso à informação pública.",
            "options": {"A": "Procedimentos objetivos e ágeis, transparentes e claros.",
                        "B": "Somente mediante decisão judicial prévia e fundamentada.",
                        "C": "Apenas para servidores públicos em exercício do cargo.",
                        "D": "De forma discricionária, sem prazo nem linguagem clara.",
                        "E": "Mediante pagamento de taxa proporcional ao documento."},
            "answer": "A", "artigo": artigo,
            "explanation": "O art. 5º impõe procedimentos objetivos e ágeis, transparentes, claros e de fácil compreensão."}


def main():
    from app.services import ai_extract, questoes_geradas as qg

    # 2. retryDelay
    assert ai_extract._espera_429('{"error":{"details":[{"retryDelay":"37s"}]}}', "") == 37
    assert ai_extract._espera_429("", "12") == 12
    assert ai_extract._espera_429("sem dica", "") is None

    # 1. candidatas extras na mesma chamada
    chamadas = []

    def fake(system, content, **kw):
        chamadas.append(system[:20])
        if "revisor" in system:
            return {"respostas": ["A", "A", "X", "A", "X", "A", "X", "A"]}
        assert "exatamente 8" in content[0]["text"], content[0]["text"][:200]
        return {"questions": [_q(n) for n in range(1, 9)]}

    orig = qg.ai_extract.call_with_system
    orig_avail = qg.ai_extract.available
    qg.ai_extract.call_with_system = fake
    qg.ai_extract.available = lambda: True
    try:
        out = qg.generate("Lei nº 12.527/2011", LEI, "5", 5, novo=True)
    finally:
        qg.ai_extract.call_with_system = orig
        qg.ai_extract.available = orig_avail
    assert out["entregues"] == 5, out
    assert len(chamadas) == 2, chamadas  # gerar + conferir, sem lote extra

    # 3. fila Spider
    from fastapi.testclient import TestClient
    from app.database import Base, SessionLocal, engine
    from app.main import app
    from app.models import LegalText, User
    from app.services import auth as auth_svc

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    jon = User(email="jon@exemplo.com", name="Jon",
               password_hash=auth_svc.hash_senha("senha-do-jon"))
    ana = User(email="ana@exemplo.com", name="Ana",
               password_hash=auth_svc.hash_senha("senha-da-ana"))
    db.add_all([jon, ana,
                LegalText(owner_id="local-dev", key="lai", content=LEI,
                          url="https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm")])
    db.commit()
    tok_jon, _ = auth_svc.criar_sessao(db, jon)
    tok_ana, _ = auth_svc.criar_sessao(db, ana)
    db.close()
    client = TestClient(app)
    HJ = {"Authorization": f"Bearer {tok_jon}"}
    HA = {"Authorization": f"Bearer {tok_ana}"}

    # visitante e não-admin não abrem geração Spider
    assert client.post("/lei-seca/lai/questoes/spider",
                       json={"articles": "5", "quantidade": 2}).status_code == 401
    assert client.post("/lei-seca/lai/questoes/spider", headers=HA,
                       json={"articles": "5", "quantidade": 2}).status_code == 403

    r = client.post("/lei-seca/lai/questoes/spider", headers=HJ,
                    json={"articles": "5", "quantidade": 2})
    assert r.status_code == 201, r.text
    pedido = r.json()
    assert pedido["estado"] == "enviado" and pedido["task_id"], pedido
    tid = pedido["task_id"]

    r = client.get(f"/lei-seca/questoes/spider/{tid}", headers=HJ)
    assert r.json()["estado"] == "enviado", r.text
    # outra conta não lê o pedido
    assert client.get(f"/lei-seca/questoes/spider/{tid}",
                      headers=HA).status_code == 404

    # Spider processa pela API de agentes existente
    HK = {"x-agent-key": "chave-spider-de-teste-s124"}
    r = client.get("/agents/tasks?status=pending", headers=HK)
    tarefas = [t for t in r.json()["tasks"] if t["id"] == tid]
    assert tarefas and "art. 5" in tarefas[0]["body"], r.text[:500]
    assert client.post(f"/agents/tasks/{tid}/claim", headers=HK).status_code == 200
    r = client.get(f"/lei-seca/questoes/spider/{tid}", headers=HJ)
    assert r.json()["estado"] == "gerando", r.text

    entrega = {"questions": [_q(1), _q(2, artigo="art. 999")]}
    # art. 999 fora do trecho: servidor descarta, entrega só a válida
    r = client.post(f"/agents/tasks/{tid}/responses", headers=HK,
                    json={"result": "done", "body": json.dumps(entrega)})
    assert r.status_code == 200, r.text
    r = client.get(f"/lei-seca/questoes/spider/{tid}", headers=HJ)
    fim = r.json()
    assert fim["estado"] == "pronto" and len(fim["questions"]) == 1, fim
    assert fim["questions"][0]["artigo"] == "art. 5º"
    assert "1" in fim["aviso"] and "2" in fim["aviso"], fim
    # 4. salva no banco da conta com selo, sem duplicar, nunca oficial
    from app.models import Question
    db = SessionLocal()
    salvas = db.query(Question).filter(Question.fonte == "gerada_spider").all()
    assert len(salvas) == 1 and salvas[0].owner_id.startswith("user:"), salvas
    assert salvas[0].correct_option == "A" and "12.527" in salvas[0].topic
    db.close()
    client.get(f"/lei-seca/questoes/spider/{tid}", headers=HJ)
    db = SessionLocal()
    assert db.query(Question).filter(
        Question.fonte == "gerada_spider").count() == 1
    db.close()

    # IA comum (endpoint sem stream) tambem salva, fonte gerada_ia
    import app.main as main_mod
    orig = main_mod.questoes_geradas.generate
    main_mod.questoes_geradas.generate = lambda *a, **k: {
        "questions": [_q(7)], "labels": ["art. 5º"], "missing": [],
        "provider": "gemini", "pedidas": 1, "entregues": 1, "aviso": ""}
    try:
        for _ in range(2):
            r = client.post("/lei-seca/lai/questoes", headers=HJ,
                            json={"articles": "5", "quantidade": 5})
            assert r.status_code == 200, r.text
    finally:
        main_mod.questoes_geradas.generate = orig
    db = SessionLocal()
    ia = db.query(Question).filter(Question.fonte == "gerada_ia").all()
    assert len(ia) == 1 and ia[0].answer_verified is True, ia
    assert db.query(Question).filter(
        Question.fonte == "oficial_fcc").count() == 0
    db.close()
    print("S-124 OK")


if __name__ == "__main__":
    main()
