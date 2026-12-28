"""S-348: indice/busca da Lei seca triplicava a CF e truncava leis.

O catalogo tem a CF em 3 entradas (cf88 em Legislação, cf88 de novo em
Conhecimentos Jurídicos, cf88-b em Constitucional) e a LC 80/1994 em
2. indice_busca indexava TODOS os paragrafos de cada entrada: a CF
entrava 3x, estourava o teto de 8.000 paragrafos e as leis seguintes
do catalogo ficavam truncadas/fora do indice. busca() devolvia o mesmo
trecho da CF 3x, comendo o limite de resultados.

Correcao: paragrafo indexado/buscado uma vez por chave canonica
(cf88-b -> cf88; mesma key repetida idem). Titulo de cada entrada do
catalogo continua no indice (navegacao por materia).
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s348-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, LegalText
from app.services import cockpit

DONO = "aluno:s348"
# CF grande o bastante para, triplicada, passar do teto de 8.000 e
# empurrar a lei seguinte (LC 80) para fora do indice.
CF = "\n".join(f"Art. {i}. paragrafo constitucional marcador348 {i}"
               for i in range(1, 3001))
LC80 = "Art. 1. paragrafo da defensoria marcador348lc80"


def _db():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add_all([
        LegalText(owner_id=cockpit.OWNER_ACERVO, key="cf88", content=CF),
        LegalText(owner_id=cockpit.OWNER_ACERVO, key="lc80-1994",
                  content=LC80),
    ])
    db.commit()
    return db


def test_indice_nao_triplica_cf_nem_trunca_lei_seguinte():
    db = _db()
    cockpit._INDICE_CACHE.clear()
    dados = cockpit.indice_busca(db, DONO)
    leis = dados["leis"]
    cf = [l for l in leis if l["linha"] is not None
          and "marcador348 " in l["trecho"]]
    assert len(cf) == 3000, len(cf)  # uma vez, nao 3x
    assert {l["key"] for l in cf} == {"cf88"}
    lc80 = [l for l in leis if "marcador348lc80" in l["trecho"]]
    assert len(lc80) == 1, lc80  # lei seguinte nao truncada/duplicada
    assert dados["leis_truncadas"] is False


def test_busca_nao_repete_mesmo_trecho_da_cf():
    db = _db()
    r = cockpit.busca(db, DONO, "marcador348 7")
    trechos = [(l["key"], l["linha"]) for l in r["leis"]]
    assert trechos == [("cf88", 6)], trechos
