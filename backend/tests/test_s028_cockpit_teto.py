"""S-028: item de revisao e nota de topico novos sem teto.

POST /revisao/itens cria ItemRevisao por ref nova e PUT /cockpit/nota
cria NotaTopico (ate 20 mil caracteres) por par disciplina/topico
novo, sem limite nenhum; visitante troca de id, entao teto por dono
nao segura. Correcao: teto de criacoes novas por hora
(item_revisao_novo/nota_nova, logado pela conta, visitante pelo IP
real), cobrado so quando a linha vai nascer; atualizar item/nota que
ja existe nao queima cota, nem com o teto cheio.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s028-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ItemRevisao, NotaTopico  # noqa: E402

client = TestClient(app)


def _item(aluno, ref, ip):
    return client.post(f"/revisao/itens?aluno={aluno}",
                       json={"ref": ref, "titulo": "grifo"},
                       headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def _nota(aluno, topico, ip):
    return client.put(f"/cockpit/nota?aluno={aluno}",
                      json={"disciplina": "Direito Constitucional",
                            "topico": topico, "texto": "nota"},
                      headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def test_teto_de_itens_e_notas_novos_por_hora():
    run = uuid.uuid4().hex[:8]
    aluno = f"visitante-{run}"
    ip = "9.9.9.28"
    main._uso_recente.clear()
    assert main._LIMITES_USO["item_revisao_novo"] == 500
    assert main._LIMITES_USO["nota_nova"] == 200
    main._LIMITES_USO["item_revisao_novo"] = 2
    main._LIMITES_USO["nota_nova"] = 2
    try:
        assert _item(aluno, "a", ip).status_code == 200
        assert _item(aluno, "b", ip).status_code == 200
        # atualizar item existente nao queima cota, nem com teto cheio
        assert _item(aluno, "a", ip).status_code == 200
        # terceiro item novo na hora: teto, sem gravar
        r = _item(aluno, "c", ip)
        assert r.status_code == 429, (r.status_code, r.text)
        with SessionLocal() as db:
            total = (db.query(ItemRevisao)
                     .filter_by(owner_id=f"aluno:{aluno}").count())
        assert total == 2, total
        # outro IP nao e afetado pelo teto deste
        assert _item(aluno, "c", "9.9.9.29").status_code == 200

        assert _nota(aluno, "Fundamentais", ip).status_code == 200
        assert _nota(aluno, "Organizacao", ip).status_code == 200
        # atualizar nota existente nao queima cota, nem com teto cheio
        assert _nota(aluno, "Fundamentais", ip).status_code == 200
        r = _nota(aluno, "Tributario", ip)
        assert r.status_code == 429, (r.status_code, r.text)
        with SessionLocal() as db:
            total = (db.query(NotaTopico)
                     .filter_by(owner_id=f"aluno:{aluno}").count())
        assert total == 2, total
        assert _nota(aluno, "Tributario", "9.9.9.29").status_code == 200
    finally:
        main._LIMITES_USO["item_revisao_novo"] = 500
        main._LIMITES_USO["nota_nova"] = 200
