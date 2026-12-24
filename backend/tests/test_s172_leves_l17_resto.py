"""S-172 lote leves L17-resto (auditoria 2026-12-23).

L17: (a) banco.base_ativada escreve/commita em caminho de leitura —
duas leituras simultaneas do mesmo visitante antigo inserem a mesma
PK e a segunda estoura IntegrityError (500) em vez de reler a linha.
(b) banco_spider: item malformado no banco-spider.json (sem lei/id/
artigo/enunciado/alts/gab/comentario, parte sem kind/id, JSON que nao
e lista) dava KeyError/TypeError na rota em vez de ser ignorado.
(c) mapas.detectar_tipo recusava <SVG maiusculo e aceitava qualquer
arquivo comecando com "BM" como BMP.
Curadoria (outra parte do L17) ja foi fechada no S-160.
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s172-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, BancoUsuario  # noqa: E402
from app.services import banco, banco_spider, mapas  # noqa: E402


def test_base_ativada_corrida_de_pk_nao_estoura():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    db1, db2 = fabrica(), fabrica()
    dono = "aluno:corrida-s172"
    db1.add(Attempt(owner_id=dono, question_id=1, selected_option="A",
                    is_correct=True))
    db1.commit()
    # outra leitura simultanea ja gravou a linha (ainda nao vista por db1
    # se ela reler depois) — simula inserindo por db2 entre a checagem
    # e o commit de db1 via monkeypatch do get
    original_get = db1.get
    estado = {"injetou": False}

    def get_com_corrida(modelo, pk, *a, **k):
        linha = original_get(modelo, pk, *a, **k)
        if modelo is BancoUsuario and linha is None and not estado["injetou"]:
            estado["injetou"] = True
            db2.add(BancoUsuario(owner_id=dono, base_ativada=True))
            db2.commit()
        return linha

    db1.get = get_com_corrida
    try:
        assert banco.base_ativada(db1, dono) is True
    finally:
        db1.get = original_get
    # sessao segue utilizavel depois da corrida
    assert banco.base_ativada(db1, dono) is True


def _questao_valida():
    return {
        "id": "bs-s172-1", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": "Enunciado de teste suficientemente longo?",
        "alts": {"A": "certo texto", "B": "errado texto", "C": "x",
                 "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }


def test_banco_spider_item_malformado_e_ignorado():
    valido = _questao_valida()
    malformados = [
        "lixo", 42, None, {},
        {"lei": "cf88"},  # sem id/artigo/...
        {**valido, "id": "bs-s172-2", "artigo": "cinco"},
        {**valido, "id": "bs-s172-3", "alts": "nao-e-dict"},
        {**valido, "id": "bs-s172-4", "parte": {"sem_kind": True}},
        {**valido, "id": "bs-s172-5", "parte": "caput"},
    ]
    banco_spider._BANCO = malformados + [valido]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert len(r["questions"]) == 1
    assert r["questions"][0]["id"] == "bs-s172-1"


def test_banco_spider_json_nao_lista_nao_quebra(monkeypatch=None):
    banco_spider._BANCO = {"nao": "lista"}
    try:
        # _carregar devolve o que esta em cache; buscar nao pode estourar
        try:
            r = banco_spider.buscar("cf88", "5", 5)
            assert r["questions"] == []
        except (TypeError, KeyError, AttributeError) as e:
            raise AssertionError(f"buscar estourou com cache nao-lista: {e!r}")
    finally:
        banco_spider._BANCO = None


def test_mapas_svg_maiusculo_e_bmp_de_verdade():
    assert mapas.detectar_tipo(b"<SVG xmlns='x' width='10'></SVG>") == "image/svg+xml"
    assert mapas.detectar_tipo(b"<?xml version='1.0'?><SVG></SVG>") == "image/svg+xml"
    assert mapas.detectar_tipo(b"<!DOCTYPE SVG><svg></svg>") == "image/svg+xml"
    # "BM" solto nao e BMP: cabecalho BMP tem reservado zerado e offset sane
    assert mapas.detectar_tipo(b"BM" + b"texto qualquer aqui!") is None
    bmp = b"BM" + struct.pack("<IHHI", 54, 0, 0, 54) + b"\x28\x00\x00\x00" + b"\x00" * 36
    assert mapas.detectar_tipo(bmp) == "image/bmp"
    # SVG legitimo minusculo segue aceito; html nao vira svg
    assert mapas.detectar_tipo(b"<svg xmlns='x'></svg>") == "image/svg+xml"
    assert mapas.detectar_tipo(b"<html><body>oi</body></html>") is None
