"""S-811: JPEG XL valido (codestream FF 0A ou container com a
assinatura "JXL ") era recusado como mapa: a deteccao por
assinatura cobria JPG/PNG/AVIF/HEIC/TIFF/BigTIFF (S-787), mas
nao o JXL, formato de imagem comum exportado por editores.
Arquivo sem a assinatura segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402

_CONTAINER = b"\x00\x00\x00\x0cJXL \x0d\x0a\x87\x0a" + b"\x00" * 32
_CODESTREAM = b"\xff\x0a" + b"\x00" * 32


def test_jpeg_xl_detectado_pela_assinatura():
    assert detectar_tipo(_CONTAINER) == "image/jxl"
    assert detectar_tipo(_CODESTREAM) == "image/jxl"
    assert eh_imagem("image/jxl")
    assert rotulo("image/jxl") == "JXL"


def test_sem_assinatura_jxl_segue_recusado():
    assert detectar_tipo(b"\xff\x0b" + b"\x00" * 32) is None
    assert detectar_tipo(b"\x00\x00\x00\x0cJXL " + b"\x00" * 32) is None
    assert detectar_tipo(b"texto comum renomeado para mapa.jxl") is None
