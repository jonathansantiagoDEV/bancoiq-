"""Lote 1 backend/dados (v17.14): fuso do /hoje, SSRF da lei seca,
teto de sincronização, CORS e parser do catálogo de provas.

Só dados falsos/SQLite temporário; nenhum login real, nenhuma rede.
Roda: python tests/test_lote1_backend_dados.py
"""
import gzip
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-lote1-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Attempt, Question  # noqa: E402
from app.services import cockpit, comentarios_oficiais, curadoria, lei_seca  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402


def _registrar(c, email):
    r = c.post("/auth/registrar", json={"email": email, "senha": "senha-falsa-123",
                                        "nome": "Teste", "aceitou_termos": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def teste_hoje_fuso():
    """P1.7: 01:30 UTC de 18/12 ainda é 17/12 22:30 em Fortaleza (-03)."""
    with SessionLocal() as db:
        q = Question(owner_id="local-dev", subject="Direito Constitucional",
                     topic="Direitos fundamentais", statement="Enunciado falso?",
                     option_a="a", option_b="b", option_c="c", option_d="d",
                     option_e="e", correct_option="A")
        db.add(q); db.commit(); db.refresh(q)
        # 18/12 01:00 UTC = 17/12 22:00 Fortaleza -> conta como hoje (17)
        db.add(Attempt(owner_id="aluno:teste-fuso", question_id=q.id,
                       selected_option="A", is_correct=True,
                       created_at=datetime(2026, 12, 18, 1, 0)))
        # 17/12 02:00 UTC = 16/12 23:00 Fortaleza -> ontem, não conta
        db.add(Attempt(owner_id="aluno:teste-fuso", question_id=q.id,
                       selected_option="B", is_correct=False,
                       created_at=datetime(2026, 12, 17, 2, 0)))
        db.commit()
        # preset DPE-PB explícito: cronograma semanal é do preset, conta
        # genérica (qualquer concurso) não herda matéria do dia do DPE
        out = cockpit.hoje(db, "aluno:teste-fuso",
                           agora=datetime(2026, 12, 18, 1, 30),
                           tz_offset_minutos=-180, preset="dpe-pb")
        generico = cockpit.hoje(db, "aluno:teste-fuso",
                                agora=datetime(2026, 12, 18, 1, 30),
                                tz_offset_minutos=-180)
    assert out["data"] == "2026-12-17", out["data"]
    # 17/12/2026 é quinta -> matéria do cronograma de quinta
    assert out["disciplina_do_dia"] == "Direito do Consumidor", out["disciplina_do_dia"]
    assert generico["disciplina_do_dia"] == "", generico["disciplina_do_dia"]
    assert out["indicadores"]["questoes_hoje"] == 1, out["indicadores"]


def teste_ssrf():
    assert lei_seca.host_ok("https://www.planalto.gov.br/ccivil_03/leis/l8078.htm")
    assert lei_seca.host_ok("https://WWW.PLANALTO.GOV.BR/ccivil_03/")
    assert lei_seca.host_ok("https://www.planalto.gov.br")
    assert not lei_seca.host_ok("http://www.planalto.gov.br/x")
    assert not lei_seca.host_ok("https://www.planalto.gov.br.evil.com/x")
    assert not lei_seca.host_ok("https://www.planalto.gov.br@evil.com/x")
    assert not lei_seca.host_ok("https://evil.com/x")
    assert not lei_seca.host_ok("https://www.planalto.gov.br:8443/x")
    assert not lei_seca.host_ok("https://127.0.0.1/admin")
    # redirect para fora da allowlist é recusado; para oficial, segue
    handler = lei_seca._RedirectSeguro()
    import urllib.request
    req = urllib.request.Request("https://www.planalto.gov.br/x")
    try:
        handler.redirect_request(req, None, 302, "Found", {},
                                 "https://evil.com/rouba")
        raise AssertionError("redirect SSRF aceito")
    except ValueError:
        pass
    novo = handler.redirect_request(req, None, 302, "Found", {},
                                    "https://www.planalto.gov.br/y")
    assert novo is not None and "planalto" in novo.full_url
    # gzip com saída acima do teto não explode a memória
    bomba = gzip.compress(b"0" * (2 * 1024 * 1024))
    try:
        lei_seca._descomprimir_gzip(bomba, limite=1024 * 1024)
        raise AssertionError("gzip sem teto de saída")
    except ValueError:
        pass
    assert lei_seca._descomprimir_gzip(gzip.compress(b"ok"), limite=1024) == b"ok"


def teste_put_url_e_sync(c):
    admin = _registrar(c, "dono-lote1@exemplo.com")
    # PUT com content + url fora da allowlist: url não pode ser gravada
    r = c.put("/lei-seca/cepb", headers=admin, json={
        "content": "Art. 1º texto colado falso com tamanho suficiente.",
        "url": "https://evil.com/lei"})
    assert r.status_code == 400, r.text
    r = c.put("/lei-seca/cepb", headers=admin,
              json={"url": "https://evil.com/lei"})
    assert r.status_code == 400, r.text

    # atualizadoEm absurdo: teto agora+5min, sem 500
    teto = int(time.time() * 1000) + 5 * 60 * 1000 + 60_000
    r = c.put("/cronometro", headers=admin,
              json={"estado": {"v": 1}, "atualizadoEm": 10**18})
    assert r.status_code == 200, r.text
    assert r.json()["aceito"] is True and r.json()["atualizadoEm"] <= teto, r.json()
    r = c.put("/estado", headers=admin, json={"itens": {
        "bancoiq_teste_lote1": {"valor": {"x": 1}, "atualizadoEm": 10**18}}})
    assert r.status_code == 200, r.text
    assert r.json()["itens"]["bancoiq_teste_lote1"]["atualizadoEm"] <= teto

    # destaques: ISO com fuso converte para UTC (não só apaga o fuso)
    aluno = "visitante-lote1"
    r = c.put(f"/destaques/sincronizar?aluno={aluno}", json={"itens": [{
        "client_id": "d1", "scope": "lei:cf88:1", "inicio": 0, "fim": 5,
        "texto": "Art. 1", "atualizado_em": "2026-12-17T22:00:00-03:00"}],
        "removidos": []})
    assert r.status_code == 200, r.text
    r = c.get(f"/destaques?aluno={aluno}")
    itens = r.json()["itens"]
    assert itens and itens[0]["atualizado_em"] == "2026-12-18T01:00:00Z", itens
    # destaque com data anos à frente também ganha teto
    r = c.put(f"/destaques/sincronizar?aluno={aluno}", json={"itens": [{
        "client_id": "d2", "scope": "lei:cf88:2", "inicio": 0, "fim": 5,
        "texto": "Art. 2", "atualizado_em": "2099-01-01T00:00:00Z"}],
        "removidos": []})
    assert r.status_code == 200, r.text
    r = c.get(f"/destaques?aluno={aluno}")
    d2 = [i for i in r.json()["itens"] if i["client_id"] == "d2"][0]
    limite = (datetime.utcnow() + timedelta(minutes=6)).isoformat() + "Z"
    assert d2["atualizado_em"] <= limite, d2


def teste_cors(c):
    def origem(o):
        r = c.options("/health", headers={
            "Origin": o, "Access-Control-Request-Method": "GET"})
        return r.headers.get("access-control-allow-origin")
    assert origem("https://bancoiq.vercel.app") == "https://bancoiq.vercel.app"
    assert origem("https://bancoiq-git-main-equipe.vercel.app")
    assert origem("https://evil.vercel.app") is None
    assert origem("https://bancoiq.vercel.app.evil.com") is None
    assert origem("https://outro-projeto.vercel.app") is None


TEXTO_CATALOGO = """Prova oficial FCC - TRT18 (GO) (2023) - Analista - nível superior
Questões oficiais aproveitadas, com gabarito oficial FCC (Tipo 001).

Questão 1 - Administrativo - Servidores públicos - Lei 8.112/1990
Nos termos da Lei nº 8.112/1990, o retorno à atividade de servidor mediante
aproveitamento tem como condição que esse servidor
A) esteja em disponibilidade.
B) seja novamente aprovado em concurso público.
C) não tenha sido apenado com advertência.
D) tenha se aposentado.
E) trabalhe em sede diversa do novo cargo.
Gabarito: A
Comentário: Gabarito oficial FCC (TRT18 (GO), 2023, Analista Judiciário,
questão 30, Tipo 001): alternativa A. Questão oficial de prova anterior.

Questão 2 - Administração Pública - Administração Pública
A avaliação do desempenho de colaboradores com base na metodologia dos
Incidentes Críticos toma por base
A) apenas o registro de erros do avaliado.
B) o resultado de testes de prontidão.
C) aspectos do comportamento considerados extremos.
D) um modelo ideal de atuação para cada cargo.
E) a autoavaliação do colaborador.
Gabarito: C
Comentário: Gabarito oficial FCC (TRT18 (GO), 2023, Analista Judiciário,
questão 45, Tipo 001): alternativa C. Questão oficial de prova anterior.

Questão 3 - Legislação da Defensoria - Conhecimentos Jurídicos e
Institucionais
Segundo a Lei Complementar nº 80/1994, a Defensoria Pública é
A) órgão do Poder Judiciário.
B) instituição essencial à função jurisdicional do Estado.
C) autarquia estadual.
D) empresa pública.
E) fundação privada.
Gabarito: B
Comentário: Gabarito oficial FCC, questão 3, Tipo 001: alternativa B.
"""


def teste_parser_catalogo():
    r = parse_questions(TEXTO_CATALOGO)
    qs = r["questions"]
    assert r["found"] == 3, [(q["number"], q["statement"][:80]) for q in qs]
    q1, q2, q3 = qs
    assert (q1["subject"], q1["topic"]) == (
        "Administrativo", "Servidores públicos - Lei 8.112/1990"), q1
    assert q1["statement"].startswith("Nos termos da Lei"), q1["statement"]
    assert q1["correct"] == "A" and all(q1["options"].values()), q1
    assert (q2["subject"], q2["topic"]) == (
        "Administração Pública", "Administração Pública"), q2
    assert q2["statement"].startswith("A avaliação do desempenho"), q2["statement"]
    assert q2["correct"] == "C" and all(q2["options"].values()), q2
    assert q3["topic"] == "Conhecimentos Jurídicos e Institucionais", q3
    assert q3["statement"].startswith("Segundo a Lei"), q3["statement"]
    for q in qs:
        assert "Tipo 001): alternativa" not in q["statement"], q
        assert "Gabarito:" not in q["statement"], q
        assert "Comentário:" not in q["statement"], q


def teste_catalogo_real():
    """Todas as provas preparadas: nenhuma questão some, nenhum cabeçalho
    vaza, tópico 'A classificar' cai drasticamente (antes: 522/593)."""
    from app.services.ingestion import extract_text
    from app.services import saneamento
    provas = sorted((Path(__file__).parent.parent / "app" / "data" / "provas").glob("*"))
    total = a_classificar = 0
    for f in provas:
        txt = extract_text(f, f.suffix)
        r = parse_questions(txt)
        import re
        cabecalhos = len(re.findall(r"^Questão \d+ [-|] ", txt, re.M))
        assert r["found"] == cabecalhos, (f.name, r["found"], cabecalhos)
        assert r["with_answer"] == r["found"], (f.name, r["with_answer"], r["found"])
        for q in r["questions"]:
            saneamento.curar(q, txt)
            assert "Tipo 001): alternativa" not in q["statement"], (f.name, q["number"])
            assert not re.match(
                r"(Português|Constitucional|Administrativo|Administração Pública|"
                r"Direitos Humanos|Pessoa com Deficiência|Criança|Idoso|Mulher|"
                r"Consumidor|Legislação|Conhecimentos|Situação de Rua)\s*[-–—]\s",
                q["statement"]), (f.name, q["number"], q["statement"][:100])
            assert all(q["options"].values()), (f.name, q["number"], q["options"])
            total += 1
            if curadoria.topico_canonico(q["subject"], q["topic"]) == "A classificar":
                a_classificar += 1
        if "trt18-analista" in f.name:
            por_numero = {q["number"]: q for q in r["questions"]}
            # original Q30 = preparada 17; original Q45 = preparada 32
            assert por_numero[17]["correct"] == "A", por_numero[17]
            assert por_numero[17]["statement"].startswith("Nos termos"), por_numero[17]
            assert por_numero[32]["correct"] == "C", por_numero[32]
            assert all(por_numero[32]["options"].values()), por_numero[32]
    print(f"catálogo: {total} questões, tópico a classificar: {a_classificar}")
    assert total >= 590 and a_classificar < 260, (total, a_classificar)


def teste_aplicar_assunto():
    item = {"orgao": "TRT18 (GO)", "ano": "2023", "nivel": "superior",
            "disciplina": "Administrativo",
            "assunto": "Servidores públicos - Lei 8.112/1990", "gab": "A",
            "enunciado": "Nos termos da Lei nº 8.112/1990, o retorno à atividade "
                         "de servidor mediante aproveitamento tem como condição "
                         "que esse servidor",
            "alts": {"A": "esteja em disponibilidade."},
            "comentario": "Correta a A: aproveitamento exige disponibilidade."}
    original = comentarios_oficiais.carregar
    comentarios_oficiais.carregar = lambda: [item]
    try:
        with SessionLocal() as db:
            q = Question(
                owner_id="local-dev", subject="Administração Pública Aplicada às Defensorias",
                topic="Não classificado", fonte="oficial_fcc", orgao="TRT18 (GO)",
                year=2023, nivel="superior", correct_option="A",
                statement="Administrativo - Servidores públicos - Lei 8.112/1990 "
                          + item["enunciado"],
                option_a="esteja em disponibilidade.", option_b="b",
                option_c="c", option_d="d", option_e="e",
                explanation="Gabarito oficial FCC... confira o fundamento.")
            db.add(q); db.commit(); db.refresh(q)
            out = comentarios_oficiais.aplicar(db, "local-dev")
            db.refresh(q)
            assert out["atualizadas"] == 1, out
            assert q.topic == "Servidores públicos - Lei 8.112/1990", q.topic
            # S-090 (auditoria G3): disciplina gravada nao e sobrescrita
            # pelo catalogo no boot (correcao manual preservada); so
            # placeholder ("A classificar") e preenchido.
            assert q.subject == "Administração Pública Aplicada às Defensorias", q.subject
            assert q.statement == item["enunciado"], q.statement
            assert q.explanation == item["comentario"]
            # idempotente
            out2 = comentarios_oficiais.aplicar(db, "local-dev")
            assert out2["atualizadas"] == 0, out2
    finally:
        comentarios_oficiais.carregar = original


def main():
    teste_hoje_fuso()
    teste_ssrf()
    c = TestClient(app)
    teste_put_url_e_sync(c)
    teste_cors(c)
    teste_parser_catalogo()
    teste_aplicar_assunto()
    teste_catalogo_real()
    print("LOTE1 OK: fuso, SSRF, sync, CORS, parser do catálogo, assunto")


if __name__ == "__main__":
    main()
