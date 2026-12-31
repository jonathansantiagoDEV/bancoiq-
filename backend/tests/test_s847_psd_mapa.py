"""S-847: PSD/PSB valido (assinatura "8BPS", versao 1/2,
reservado zerado, canais 1-56, dimensoes nao-zero, depth
1/8/16/32, modo de cor conhecido) era recusado como mapa:
a deteccao por assinatura cobria JPG/PNG/AVIF/HEIC/TIFF/
JXL/JP2/QOI, mas nao o PSD, arquivo-fonte comum de mapa
mental feito em editor de imagem. Arquivo sem a
assinatura ou com cabecalho invalido segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402


def _psd(versao=1, reservado=b"\x00" * 6, canais=3, altura=600,
         largura=800, depth=8, modo=3):
    return (b"8BPS" + versao.to_bytes(2, "big") + reservado
            + canais.to_bytes(2, "big")
            + altura.to_bytes(4, "big")
            + largura.to_bytes(4, "big")
            + depth.to_bytes(2, "big")
            + modo.to_bytes(2, "big") + b"\x00" * 32)


def test_psd_detectado_pela_assinatura():
    assert detectar_tipo(_psd()) == "image/vnd.adobe.photoshop"
    assert detectar_tipo(_psd(versao=2)) == "image/vnd.adobe.photoshop"
    assert eh_imagem("image/vnd.adobe.photoshop")
    assert rotulo("image/vnd.adobe.photoshop") == "PSD"


def test_sem_assinatura_psd_segue_recusado():
    assert detectar_tipo(b"8BPX" + _psd()[4:]) is None
    assert detectar_tipo(_psd(versao=3)) is None
    assert detectar_tipo(_psd(reservado=b"\x01" + b"\x00" * 5)) is None
    assert detectar_tipo(_psd(canais=0)) is None
    assert detectar_tipo(_psd(canais=57)) is None
    assert detectar_tipo(_psd(largura=0)) is None
    assert detectar_tipo(_psd(altura=0)) is None
    assert detectar_tipo(_psd(depth=7)) is None
    assert detectar_tipo(_psd(modo=5)) is None
    assert detectar_tipo(b"texto comum renomeado para mapa.psd") is None
