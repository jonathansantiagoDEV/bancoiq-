"""S-823: JPEG 2000 valido (container com a assinatura
"jP  " ou codestream FF 4F FF 51) era recusado como mapa: a
deteccao por assinatura cobria JPG/PNG/AVIF/HEIC/TIFF/JXL
(S-811), mas nao o JP2, formato de imagem exportado por
editores e scanners. Arquivo sem a assinatura segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402

_CONTAINER = b"\x00\x00\x00\x0cjP  \x0d\x0a\x87\x0a" + b"\x00" * 32
_CODESTREAM = b"\xff\x4f\xff\x51" + b"\x00" * 32


def test_jpeg2000_detectado_pela_assinatura():
    assert detectar_tipo(_CONTAINER) == "image/jp2"
    assert detectar_tipo(_CODESTREAM) == "image/jp2"
    assert eh_imagem("image/jp2")
    assert rotulo("image/jp2") == "JP2"


def test_sem_assinatura_jp2_segue_recusado():
    assert detectar_tipo(b"\xff\x4f\xff\x52" + b"\x00" * 32) is None
    assert detectar_tipo(b"\x00\x00\x00\x0cjP  " + b"\x00" * 32) is None
    assert detectar_tipo(b"texto comum renomeado para mapa.jp2") is None
