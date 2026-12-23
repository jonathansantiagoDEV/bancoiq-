"""S-041: pacote offline sem teto.

GET /offline/pacote nao tinha limite nenhum: cada chamada carrega
TODAS as questoes do dono (sem LIMIT no SQL), filtra em Python,
serializa o pacote inteiro em JSON so para medir o tamanho e devolve
ate ~12 MB. Repetir em loop prendia CPU/banda sem limite, e o
visitante trocando o id do aparelho (?aluno=) escapava de qualquer
cota por dono. Correcao: teto por hora (offline_pacote em
_LIMITES_USO; logado pela conta, visitante pelo IP real), cobrado
depois do 400 de nivel invalido e ANTES de montar o pacote.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s041-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_teto_pacote_offline_visitante_por_ip():
    montagens = []
    original = main.offline_svc.montar_pacote

    def _montar_falso(db, owners, disciplina="", nivel="medio", preset=None):
        montagens.append((disciplina, nivel))
        return {"disciplina": disciplina, "nivel": nivel, "total": 0,
                "tamanho_bytes": 2, "baixado_em": "2026-12-23T00:00:00Z",
                "questoes": []}

    assert main._LIMITES_USO["offline_pacote"] == 30
    main._LIMITES_USO["offline_pacote"] = 2
    main.offline_svc.montar_pacote = _montar_falso
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.41"}
        # nivel invalido: 400 sem queimar cota nem montar pacote
        r = client.get("/offline/pacote?aluno=aparelho-s041&nivel=xxx",
                       headers=cab)
        assert r.status_code == 400, (r.status_code, r.text)
        assert montagens == []
        for _ in range(2):
            r = client.get("/offline/pacote?aluno=aparelho-s041",
                           headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        assert len(montagens) == 2
        # terceira do mesmo IP: 429 ANTES de montar, mesmo trocando
        # o id do aparelho
        r = client.get("/offline/pacote?aluno=outro-aparelho-s041",
                       headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        assert len(montagens) == 2
        # outro IP tem cota propria e baixa normal
        r = client.get("/offline/pacote?aluno=aparelho-s041",
                       headers={"x-forwarded-for": "1.2.3.4, 9.9.9.42"})
        assert r.status_code == 200, (r.status_code, r.text)
        assert len(montagens) == 3
    finally:
        main.offline_svc.montar_pacote = original
        main._LIMITES_USO["offline_pacote"] = 30
