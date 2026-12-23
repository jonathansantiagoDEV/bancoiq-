"""Conector MCP: chave da conta (gerar/listar/revogar) + ferramentas
somente leitura com isolamento entre contas. Banco temporário do rodador."""
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app import models  # noqa: F401  (registra as tabelas)
from app.mcp_connector import router
from app.models import Attempt, BancoUsuario, LegalText, Question, User
from app.services import auth as auth_svc


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    u = User(email="mcp@exemplo.com", name="Teste", password_hash="x",
             concurso_json=json.dumps({"nome": "DPE-PB", "materias": ["Português"]}))
    db.add(u); db.commit(); db.refresh(u)
    token, _ = auth_svc.criar_sessao(db, u)
    q = Question(owner_id="local-dev", subject="Direito Administrativo",
                 topic="Processo administrativo", statement="Anulação de ato ilegal?",
                 option_a="Sim", option_b="Não", correct_option="A",
                 explanation="Art. 53", answer_verified=True)
    outra = Question(owner_id="user:999", subject="Segredo", topic="x",
                     statement="questão de outra conta", option_a="a",
                     correct_option="A", answer_verified=True)
    db.add_all([q, outra]); db.commit(); db.refresh(q)
    db.add(Attempt(owner_id=f"user:{u.id}", question_id=q.id,
                   selected_option="B", is_correct=False))
    # S-091 (auditoria M3): acervo base no MCP so com banco pessoal
    # ativado, igual ao site; conta nova sem ativar nao le a base.
    db.add(BancoUsuario(owner_id=f"user:{u.id}", base_ativada=True))
    db.add(LegalText(owner_id="local-dev", key="l9784",
                     url="https://www.planalto.gov.br/leis/l9784.htm",
                     content="Art. 1 texto.\nArt. 53 A Administração deve anular "
                             "atos ilegais.\nArt. 54 prazo."))
    db.commit(); db.close()

    app = FastAPI(); app.include_router(router)
    c = TestClient(app)
    sessao = {"Authorization": f"Bearer {token}"}
    assert c.post("/mcp/chaves", json={}).status_code == 401
    r = c.post("/mcp/chaves", json={"nome": "IA teste"}, headers=sessao)
    assert r.status_code == 200, r.text
    chave, kid = r.json()["chave"], r.json()["id"]
    assert chave not in c.get("/mcp/chaves", headers=sessao).text

    def rpc(metodo, params=None, headers=None):
        return c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": metodo,
                                    "params": params or {}},
                      headers=headers if headers is not None
                      else {"Authorization": f"Bearer {chave}"})

    assert rpc("initialize", headers={}).status_code == 401
    assert rpc("initialize", {"protocolVersion": "2025-03-26"}).json()["result"]["serverInfo"]["name"] == "editalize"
    nomes = [t["name"] for t in rpc("tools/list").json()["result"]["tools"]]
    assert nomes == ["edital_da_conta", "progresso_resumo", "questoes_buscar",
                     "erros_recentes", "lei_seca_catalogo", "lei_seca_ler"], nomes

    def chama(nome, args=None):
        r = rpc("tools/call", {"name": nome, "arguments": args or {}}).json()["result"]
        assert not r["isError"], (nome, r)
        return r["structuredContent"]

    assert chama("edital_da_conta")["concurso"]["nome"] == "DPE-PB"
    prog = chama("progresso_resumo")
    assert prog["respostas"] == 1 and prog["acertos"] == 0
    achadas = chama("questoes_buscar", {"disciplina": "administrativo",
                                        "incluir_gabarito": True})
    assert achadas["total_retornado"] == 1
    assert achadas["questoes"][0]["gabarito"] == "A"
    # Isolamento: questão pessoal de outra conta nunca aparece.
    assert chama("questoes_buscar", {"texto": "outra conta"})["total_retornado"] == 0
    # Sem pedir gabarito, gabarito não sai.
    sem = chama("questoes_buscar", {"disciplina": "administrativo"})
    assert "gabarito" not in sem["questoes"][0]
    assert chama("erros_recentes")["erros"][0]["respondeu"] == "B"
    assert any(n["chave"] == "l9784" for n in chama("lei_seca_catalogo")["normas"])
    lei = chama("lei_seca_ler", {"chave": "l9784", "artigo": "53"})
    assert "anular" in lei["texto"] and "Art. 54" not in lei["texto"]

    assert c.delete(f"/mcp/chaves/{kid}", headers=sessao).status_code == 200
    assert rpc("tools/list").status_code == 401
    print("test_mcp_conector PASS")


if __name__ == "__main__":
    main()
