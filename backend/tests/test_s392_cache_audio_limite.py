"""S-392: cache de audio furava o limite e servia media_type cru.

1) A limpeza somava a coluna `tamanho`: linha legada com
   tamanho=0/errado e dados grandes nao contava, entao o cache
   real passava do teto sem limpar nada.
2) Audio unico maior que o teto era excluido da propria limpeza
   (hash != novo) e ficava guardado acima do limite para sempre.
3) media_type gravado era devolvido como veio: linha com
   "text/html" servia os bytes do audio como HTML.
4) A chave nao incluia o ritmo (RITMO_EDGE): mudar o ritmo sem
   trocar VERSAO_VOZ servia audio sintetizado no ritmo antigo.
Chave segue incluindo texto+voz+versao (sem dono: audio e
deterministico do texto que o proprio usuario pediu).
"""
import os, sys, tempfile
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s392-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
from app.database import SessionLocal, engine  # noqa: E402
from app.models import LeituraAudioCache  # noqa: E402
from app.services import leitura_voz  # noqa: E402

LeituraAudioCache.__table__.create(bind=engine, checkfirst=True)
leitura_voz.CACHE_MAX_BYTES = 3000


def _limpar():
    db = SessionLocal()
    db.query(LeituraAudioCache).delete()
    db.commit(); db.close()


def _hashes():
    db = SessionLocal()
    hs = {h for (h,) in db.query(LeituraAudioCache.hash).all()}
    db.close()
    return hs


def test_tamanho_legado_errado_nao_fura_o_teto():
    _limpar()
    db = SessionLocal()
    db.add(LeituraAudioCache(
        hash=leitura_voz._hash("texto antigo"), media_type="audio/mpeg",
        tamanho=0, dados=b"a" * 2500,
        ultimo_uso=datetime.utcnow() - timedelta(days=1)))
    db.commit(); db.close()
    leitura_voz._cache_guardar("texto novo", b"b" * 2500, "audio/mpeg")
    assert _hashes() == {leitura_voz._hash("texto novo")}, _hashes()


def test_audio_maior_que_o_teto_nao_fica_guardado():
    _limpar()
    leitura_voz._cache_guardar("texto gigante", b"c" * 4000, "audio/mpeg")
    assert leitura_voz._cache_buscar("texto gigante") is None
    assert _hashes() == set(), _hashes()


def test_media_type_estranho_nao_e_servido():
    _limpar()
    db = SessionLocal()
    db.add(LeituraAudioCache(
        hash=leitura_voz._hash("texto html"), media_type="text/html",
        tamanho=1500, dados=b"d" * 1500, ultimo_uso=datetime.utcnow()))
    db.commit(); db.close()
    audio, media = leitura_voz._cache_buscar("texto html")
    assert media == "audio/mpeg", media


def test_chave_inclui_ritmo():
    antes = leitura_voz._hash("mesmo texto")
    ritmo = leitura_voz.RITMO_EDGE
    try:
        leitura_voz.RITMO_EDGE = "-20%"
        assert leitura_voz._hash("mesmo texto") != antes
    finally:
        leitura_voz.RITMO_EDGE = ritmo


def test_roundtrip_texto_certo_e_miss_texto_diferente():
    _limpar()
    leitura_voz._cache_guardar("texto um", b"e" * 1500, "audio/mpeg")
    assert leitura_voz._cache_buscar("texto um") == (b"e" * 1500, "audio/mpeg")
    assert leitura_voz._cache_buscar("texto dois") is None


if __name__ == "__main__":
    test_tamanho_legado_errado_nao_fura_o_teto()
    test_audio_maior_que_o_teto_nao_fica_guardado()
    test_media_type_estranho_nao_e_servido()
    test_chave_inclui_ritmo()
    test_roundtrip_texto_certo_e_miss_texto_diferente()
    print("S-392 OK")
