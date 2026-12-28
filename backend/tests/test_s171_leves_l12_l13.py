"""S-171 lote leves L12+L13 (auditoria 2026-12-23).

L12: montar_pacote carregava/serializava TODAS as questoes antes de
conferir o teto (2.500/12 MB). Agora aborta ao cruzar o teto, sem
montar o resto.
L13: catalogo oficial assumia JSON bem formado (item nao-dict quebrava
carregar/filtrar) e o timeout httpx era por leitura, sem teto total
(servidor pingando bytes segurava a thread). Agora item malformado e
ignorado e ha prazo total do download.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s171-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Question  # noqa: E402
from app.services import catalogo, offline  # noqa: E402


def _db_com_questoes(n, tamanho=10):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    for i in range(n):
        # S-376: enunciado distinto por questao. A fixture antiga
        # repetia "x"*tamanho em todas; com o dedupe do pacote
        # offline (S-312, mesma chave_enunciado = uma so), as n
        # copias colapsavam em 1, o teto L12 nunca cruzava e o
        # total dentro do teto era 1, nao n. O codigo estava
        # certo (S-312); a fixture e que media outra coisa.
        db.add(Question(owner_id="dono-s171", subject="Direito Administrativo",
                        topic="Atos",
                        statement=f"questao numero {i} " + "x" * tamanho,
                        option_a="a", option_b="b", option_c="c",
                        option_d="d", option_e="e", correct_option="A",
                        nivel="medio"))
    db.commit()
    return db


def test_l12_aborta_no_teto_sem_montar_tudo():
    db = _db_com_questoes(50)
    montadas = []
    original = offline._questao_dict

    def contando(q):
        montadas.append(q.id)
        return original(q)

    offline._questao_dict = contando
    offline.MAX_QUESTOES_PACOTE = 5
    try:
        try:
            offline.montar_pacote(db, "dono-s171")
            raise AssertionError("devia recusar acima do teto")
        except ValueError as e:
            assert "limite" in str(e)
        # aborta ao cruzar: monta no maximo teto+1, nunca as 50
        assert len(montadas) <= 6, len(montadas)
    finally:
        offline._questao_dict = original
        offline.MAX_QUESTOES_PACOTE = 2500


def test_l12_pacote_dentro_do_teto_igual():
    db = _db_com_questoes(3)
    pacote = offline.montar_pacote(db, "dono-s171")
    assert pacote["total"] == 3
    assert pacote["tamanho_bytes"] == len(
        json.dumps(pacote["questoes"], ensure_ascii=False).encode("utf-8"))


def test_l13_catalogo_item_malformado_nao_quebra():
    caminho = os.path.join(_tmp, "catalogo.json")
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump({"provas": [
            "lixo", 42, None,
            {"id": "ok", "url_prova": "https://www.concursosfcc.com.br/p.pdf",
             "url_gabarito": "https://www.concursosfcc.com.br/g.pdf",
             "orgao": "DPE", "cargo": "Tecnico", "nivel": "medio",
             "ano": 2026, "disciplinas": [{"nome": "Portugues"}, "lixo", 7]},
            {"id": "sem-url"},
        ]}, f)
    original = catalogo.CATALOGO_PATH
    catalogo.CATALOGO_PATH = type(original)(caminho)
    try:
        provas = catalogo.carregar_catalogo()
        assert [p["id"] for p in provas] == ["ok"]
        assert catalogo.filtrar(provas, q="portugues")
        assert catalogo.filtrar(["lixo", None] + provas, q="dpe")
    finally:
        catalogo.CATALOGO_PATH = original


def test_l13_download_tem_prazo_total():
    assert getattr(catalogo, "TIMEOUT_TOTAL_S", 0) > 0

    class Resp:
        status_code = 200
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def iter_bytes(self, n):
            yield b"%PDF" + b"x" * 100
            yield b"y" * 100

    class Cliente:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def stream(self, metodo, url):
            return Resp()

    original_client = catalogo.httpx.Client
    original_total = catalogo.TIMEOUT_TOTAL_S
    catalogo.httpx.Client = Cliente
    catalogo.TIMEOUT_TOTAL_S = -1  # prazo ja vencido: 1o chunk aborta
    try:
        try:
            catalogo._baixar("https://www.concursosfcc.com.br/p.pdf",
                             espera_pdf=True)
            raise AssertionError("devia abortar pelo prazo total")
        except catalogo.DownloadOficialError as e:
            assert "tempo" in str(e).lower()
    finally:
        catalogo.httpx.Client = original_client
        catalogo.TIMEOUT_TOTAL_S = original_total
