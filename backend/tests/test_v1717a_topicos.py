"""v17.17a: fonte única de tópicos + Previdenciário fora da experiência.

listar_topicos: apelido vira disciplina do edital; Geral/Sem assunto e
tópico=disciplina caem em "A classificar"; disciplina "A classificar"
com tópico real NÃO conta como classificado; praticado só no balde
a-classificar não conta em total_topicos_praticados; Direito
Previdenciário sai só no preset dpe-pb (dado intacto, genérico vê).

Só SQLite temporário/dados falsos. Roda: python tests/test_v1717a_topicos.py
"""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-v1717a-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402,F401  (sobe tabelas)
from app.models import Attempt, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

DONO = "aluno:teste-v1717a"


def _q(db, subject, topic):
    q = Question(owner_id="local-dev", subject=subject, topic=topic,
                 statement=f"Enunciado falso {subject} {topic}?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A")
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


def _tentativa(db, q):
    db.add(Attempt(owner_id=DONO, question_id=q.id, selected_option="A",
                   is_correct=True, created_at=datetime(2026, 12, 19, 12, 0)))
    db.commit()


def teste_fonte_unica_e_previdenciario():
    with SessionLocal() as db:
        # apelido: Português -> Língua Portuguesa, tópico real, praticado
        _tentativa(db, _q(db, "Português", "Crase"))
        # Geral / Sem assunto: balde a classificar (praticado não conta)
        _tentativa(db, _q(db, "Direito Constitucional", "Geral"))
        _q(db, "Direito Constitucional", "Sem assunto")
        # tópico = disciplina: balde a classificar
        _q(db, "Direito Administrativo", "Direito Administrativo")
        # disciplina a classificar com tópico real: NÃO é classificado
        _tentativa(db, _q(db, "Não classificado", "Licitações"))
        # classificado sem prática
        _q(db, "Direito Constitucional", "Direitos fundamentais")
        # fora do edital DPE-PB, praticado
        _tentativa(db, _q(db, "Direito Previdenciário", "Benefícios"))

        generico = cockpit.listar_topicos(db, DONO)
        dpe = cockpit.listar_topicos(db, DONO, preset="dpe-pb")

    # genérico: Crase + Direitos fundamentais + Benefícios = 3 classificados
    assert generico["resumo"]["total_topicos"] == 3, generico["resumo"]
    # praticados classificados: Crase + Benefícios (Geral e Licitações fora)
    assert generico["resumo"]["total_topicos_praticados"] == 2, generico["resumo"]
    # preset DPE-PB: Previdenciário fora da experiência
    assert dpe["resumo"]["total_topicos"] == 2, dpe["resumo"]
    assert dpe["resumo"]["total_topicos_praticados"] == 1, dpe["resumo"]
    assert all(t["disciplina"] != "Direito Previdenciário"
               for t in dpe["topicos"])
    assert all(d["disciplina"] != "Direito Previdenciário"
               for d in dpe["disciplinas"])
    # apelido canonicalizado, sem disciplina duplicada
    discs = {d["disciplina"] for d in dpe["disciplinas"]}
    assert "Língua Portuguesa" in discs and "Português" not in discs, discs
    # disciplina A classificar com tópico real marca a_classificar
    lic = [t for t in dpe["topicos"] if t["topico"] == "Licitações"]
    assert lic and lic[0]["a_classificar"] is True, lic
    # topicos_com_pratica por disciplina só sobre classificados
    const = [d for d in dpe["disciplinas"]
             if d["disciplina"] == "Direito Constitucional"][0]
    assert const["topicos"] == 1, const
    assert const["topicos_com_pratica"] == 0, const


if __name__ == "__main__":
    teste_fonte_unica_e_previdenciario()
    print("test_v1717a_topicos: OK")
