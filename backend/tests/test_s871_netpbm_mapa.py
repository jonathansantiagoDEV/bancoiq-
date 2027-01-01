"""S-871: imagem Netpbm valida (PBM/PGM/PPM P1-P6 e PAM
P7, exportacao comum do GIMP/ImageMagick) era recusada como
mapa: a deteccao por assinatura cobria JPG/PNG/AVIF/HEIC/
TIFF/JXL/JP2/QOI/PSD/XCF (S-859), mas nao a familia Netpbm.
Cabecalho invalido (dimensao zero, maxval zero, raster
truncado) e texto comecando com "P6" seguem recusados.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402

_PPM = b"P6\n# mapa\n2 1\n255\n" + bytes([255, 0, 0, 0, 255, 0])
_PGM = b"P5\n2 1\n255\n" + bytes([10, 20])
_PBM = b"P4\n8 1\n" + bytes([0b10101010])
_PPM_TEXTO = b"P3\n1 1\n255\n255 0 0\n"
_PAM = (b"P7\nWIDTH 2\nHEIGHT 1\nDEPTH 3\nMAXVAL 255\n"
        b"TUPLTYPE RGB\nENDHDR\n" + bytes(6))


def test_netpbm_detectado_pela_assinatura():
    assert detectar_tipo(_PPM) == "image/x-portable-pixmap"
    assert detectar_tipo(_PGM) == "image/x-portable-graymap"
    assert detectar_tipo(_PBM) == "image/x-portable-bitmap"
    assert detectar_tipo(_PPM_TEXTO) == "image/x-portable-pixmap"
    assert detectar_tipo(_PAM) == "image/x-portable-anymap"
    assert eh_imagem(detectar_tipo(_PPM))
    assert rotulo(detectar_tipo(_PPM)) == "PPM"
    assert rotulo(detectar_tipo(_PAM)) == "PAM"


def test_netpbm_invalido_segue_recusado():
    assert detectar_tipo(b"P6\n0 1\n255\n" + bytes(32)) is None
    assert detectar_tipo(b"P6\n2 1\n0\n" + bytes(32)) is None
    assert detectar_tipo(b"P6\n2 1\n255\n" + bytes(3)) is None
    assert detectar_tipo(b"P9\n2 1\n255\n" + bytes(32)) is None
    assert detectar_tipo(b"P6 texto comum sem cabecalho valido") is None
    assert detectar_tipo(
        b"P7\nWIDTH 2\nHEIGHT 1\nDEPTH 3\nMAXVAL 255\n" + bytes(32)) is None
    assert detectar_tipo(b"texto comum sem assinatura alguma aqui") is None
