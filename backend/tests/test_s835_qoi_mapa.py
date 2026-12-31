"""S-835: QOI valido (assinatura "qoif" com largura/altura
e canais 3/4 no cabecalho) era recusado como mapa: a
deteccao por assinatura cobria JPG/PNG/AVIF/HEIC/TIFF/JXL/
JP2 (S-811/S-823), mas nao o QOI, formato de imagem comum
exportado por editores. Arquivo sem a assinatura ou com
cabecalho invalido segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402

# cabecalho QOI: "qoif" + largura/altura (big-endian) +
# canais (3=RGB, 4=RGBA) + colorspace (0=sRGB, 1=linear)
_QOI = (b"qoif" + (800).to_bytes(4, "big")
        + (600).to_bytes(4, "big") + bytes([4, 0]) + b"\x00" * 32)


def test_qoi_detectado_pela_assinatura():
    assert detectar_tipo(_QOI) == "image/qoi"
    assert eh_imagem("image/qoi")
    assert rotulo("image/qoi") == "QOI"


def test_sem_assinatura_qoi_segue_recusado():
    assert detectar_tipo(b"qoix" + _QOI[4:]) is None
    # largura zerada / canais invalidos nao sao QOI de verdade
    assert detectar_tipo(b"qoif" + b"\x00" * 32) is None
    assert detectar_tipo(
        b"qoif" + (800).to_bytes(4, "big")
        + (600).to_bytes(4, "big") + bytes([2, 0])
        + b"\x00" * 32) is None
    assert detectar_tipo(b"texto comum renomeado para mapa.qoi") is None
