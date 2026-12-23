"""S-042: lista de questoes sem teto.

GET /questions nao tinha limite nenhum: cada chamada carrega TODAS
as questoes do dono + base (sem LIMIT no SQL), descontamina
enunciado/alternativas e corrige a disciplina de cada uma em Python
e serializa o acervo inteiro (enunciado, alternativas, gabarito,
comentario). Repetir em loop prendia CPU/banda sem limite, e o
visitante trocando o id do aparelho (?aluno=) escapava de qualquer
cota por dono. O front ja cacheia a lista por 60s (loadQuestions),
entao o uso real fica bem abaixo do teto. Correcao: teto por hora
(questoes_lista em _LIMITES_USO; logado pela conta, visitante pelo
IP real), cobrado no handler, depois do 400 de filtro invalido
(dependencia filtros_prova) e antes de carregar o acervo.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s042-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_teto_lista_questoes_visitante_por_ip():
    assert main._LIMITES_USO["questoes_lista"] == 120
    main._LIMITES_USO["questoes_lista"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.42"}
        # filtro invalido: 400 sem queimar cota
        r = client.get("/questions?aluno=aparelho-s042&ano=xxx",
                       headers=cab)
        assert r.status_code == 400, (r.status_code, r.text)
        for _ in range(2):
            r = client.get("/questions?aluno=aparelho-s042", headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
            assert r.json() == []
        # terceira do mesmo IP: 429, mesmo trocando o id do aparelho
        r = client.get("/questions?aluno=outro-aparelho-s042",
                       headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria e lista normal
        r = client.get("/questions?aluno=aparelho-s042",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.43"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["questoes_lista"] = 120
