"""S-043: quadro de erros sem teto.

GET /errors nao tinha limite nenhum: cada chamada carrega TODAS as
tentativas do dono (join com a questao, sem LIMIT no SQL), corrige a
disciplina de cada uma em Python e monta topicos + cadernos com o
enunciado de cada questao errada. Repetir em loop prendia CPU/banda
sem limite, e o visitante trocando o id do aparelho (?aluno=)
escapava de qualquer cota por dono. E tela de abertura (quadro de
erros), nao polling: uso real fica bem abaixo do teto. Correcao:
teto por hora (quadro_erros em _LIMITES_USO; logado pela conta,
visitante pelo IP real), cobrado no handler antes de carregar as
tentativas.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s043-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_teto_quadro_erros_visitante_por_ip():
    assert main._LIMITES_USO["quadro_erros"] == 120
    main._LIMITES_USO["quadro_erros"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.42"}
        for _ in range(2):
            r = client.get("/errors?aluno=aparelho-s043", headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
            assert r.json() == {"topics": [], "notebooks": []}
        # terceira do mesmo IP: 429, mesmo trocando o id do aparelho
        r = client.get("/errors?aluno=outro-aparelho-s043", headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        # outro IP tem cota propria e abre normal
        r = client.get("/errors?aluno=aparelho-s043",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.43"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["quadro_erros"] = 120
