"""S-655: campo legado em BLOB na questao oficial derrubava/
travava comentarios_oficiais.aplicar (roda na subida): com
conflito de gabarito, `motivo not in q.review_reasons` com
review_reasons BLOB estoura TypeError (str in bytes) e o boot
inteiro cai; topic/explanation BLOB com o placeholder seco
("A classificar"/"Gabarito oficial... confira o fundamento")
nao casavam o placeholder em texto e nunca eram preenchidos.

Nao-texto vale vazio/placeholder (padrao S-510/S-630): o
comentario/assunto do catalogo preenche e o motivo do conflito
grava em texto, sem sobrescrever valor gravado de verdade.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s655-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import comentarios_oficiais as co  # noqa: E402

ENUN1 = ("Assinale a alternativa correta sobre os direitos e "
         "garantias fundamentais previstos na Constituicao "
         "Federal brasileira vigente.")
ENUN2 = ("Acerca da organizacao politico administrativa da "
         "Republica Federativa do Brasil, assinale a opcao "
         "correta segundo a Constituicao.")
ALTS = {"A": "Primeira alternativa longa", "B": "Segunda alternativa longa",
        "C": "Terceira alternativa longa", "D": "Quarta alternativa longa",
        "E": "Quinta alternativa longa"}


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in (ENUN1, ENUN2):
        q = Question(owner_id="local-dev", subject="Direito Constitucional",
                     topic="A classificar", statement=enunciado,
                     option_a=ALTS["A"], option_b=ALTS["B"],
                     option_c=ALTS["C"], option_d=ALTS["D"],
                     option_e=ALTS["E"], correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False, fonte="oficial_fcc",
                     orgao="DPE-PB", year=2026, nivel="medio",
                     explanation="Gabarito oficial FCC. Confira o "
                                 "fundamento no tema.")
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        # conflito (catalogo diz B) + review_reasons BLOB legado
        conn.execute(text("UPDATE questions SET review_reasons="
                          "CAST('motivo antigo' AS BLOB) WHERE id=:i"),
                     {"i": ids[0]})
        # placeholder seco gravado como BLOB nos dois campos
        conn.execute(text(
            "UPDATE questions SET topic=CAST('A classificar' AS BLOB),"
            " explanation=CAST('Gabarito oficial FCC. Confira o"
            " fundamento no tema.' AS BLOB) WHERE id=:i"),
            {"i": ids[1]})
    db.expire_all()
    co._cache = [
        {"orgao": "DPE-PB", "ano": 2026, "nivel": "medio",
         "enunciado": ENUN1, "alts": ALTS, "gab": "B",
         "comentario": "Comentario da primeira questao oficial.",
         "assunto": "Direitos fundamentais",
         "disciplina": "Direito Constitucional"},
        {"orgao": "DPE-PB", "ano": 2026, "nivel": "medio",
         "enunciado": ENUN2, "alts": ALTS, "gab": "A",
         "comentario": "Comentario da segunda questao oficial.",
         "assunto": "Organizacao do Estado",
         "disciplina": "Direito Constitucional"},
    ]
    return db, ids


def test_aplicar_com_blob_legado_nao_derruba_nem_trava():
    db, ids = _db()
    resultado = co.aplicar(db)
    assert resultado["catalogo"] == 2, resultado
    q1 = db.get(Question, ids[0])
    assert q1.needs_review is True, q1.review_reasons
    assert "gabarito conflitante" in q1.review_reasons, q1.review_reasons
    q2 = db.get(Question, ids[1])
    assert q2.explanation == "Comentario da segunda questao oficial.", \
        q2.explanation
    assert q2.topic == "Organizacao do Estado", q2.topic


if __name__ == "__main__":
    test_aplicar_com_blob_legado_nao_derruba_nem_trava()
    print("S-655 OK")
