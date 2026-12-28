"""S-404: media_type do cache de audio so conferia o prefixo
"audio/" (S-392): linha legada com "audio/mpeg\\r\\nX-Evil: 1"
era servida crua como Content-Type (injecao de cabecalho/500).
So media_type de audio conhecido vale; resto vira audio/mpeg,
inclusive ao gravar."""
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s404-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"

from app.database import SessionLocal, engine  # noqa: E402
from app.models import LeituraAudioCache  # noqa: E402
from app.services import leitura_voz  # noqa: E402

LeituraAudioCache.__table__.create(bind=engine, checkfirst=True)


def _limpar():
    db = SessionLocal()
    db.query(LeituraAudioCache).delete()
    db.commit()
    db.close()


def _gravar_cru(texto, media):
    _limpar()
    db = SessionLocal()
    db.add(LeituraAudioCache(
        hash=leitura_voz._hash(texto), media_type=media,
        tamanho=1500, dados=b"a" * 1500, ultimo_uso=datetime.utcnow()))
    db.commit()
    db.close()


def test_media_com_crlf_nao_e_servida():
    _gravar_cru("texto crlf", "audio/mpeg\r\nX-Evil: 1")
    _audio, media = leitura_voz._cache_buscar("texto crlf")
    assert media == "audio/mpeg", repr(media)


def test_media_audio_desconhecida_nao_e_servida():
    _gravar_cru("texto estranho", "audio/x-inventado; charset=utf-8")
    _audio, media = leitura_voz._cache_buscar("texto estranho")
    assert media == "audio/mpeg", repr(media)


def test_media_valida_segue_e_gravar_normaliza():
    _limpar()
    leitura_voz._cache_guardar("texto ogg", b"b" * 1500, "audio/ogg")
    assert leitura_voz._cache_buscar("texto ogg")[1] == "audio/ogg"
    leitura_voz._cache_guardar("texto sujo", b"c" * 1500,
                               "text/html\r\nX-Evil: 1")
    assert leitura_voz._cache_buscar("texto sujo")[1] == "audio/mpeg"
