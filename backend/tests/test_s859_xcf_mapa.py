"""S-859: XCF valido (assinatura "gimp xcf " + versao
"file"/"v001".."v011" + largura/altura big-endian nao-zero
+ tipo base 0/1/2) era recusado como mapa: a deteccao por
assinatura cobria JPG/PNG/AVIF/HEIC/TIFF/JXL/JP2/QOI/PSD
(S-847), mas nao o XCF, arquivo-fonte comum de mapa mental
feito no GIMP. Arquivo sem a assinatura ou com cabecalho
invalido segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.mapas import detectar_tipo, eh_imagem, rotulo  # noqa: E402


def _xcf(versao=b"v011\x00", largura=800, altura=600, tipo=0):
    return (b"gimp xcf " + versao
            + largura.to_bytes(4, "big")
            + altura.to_bytes(4, "big")
            + tipo.to_bytes(4, "big") + b"\x00" * 32)


def test_xcf_detectado_pela_assinatura():
    assert detectar_tipo(_xcf()) == "image/x-xcf"
    assert detectar_tipo(_xcf(versao=b"file\x00")) == "image/x-xcf"
    assert detectar_tipo(_xcf(versao=b"v001\x00", tipo=2)) == "image/x-xcf"
    assert eh_imagem(detectar_tipo(_xcf()))
    assert rotulo(detectar_tipo(_xcf())) == "XCF"


def test_xcf_invalido_segue_recusado():
    assert detectar_tipo(b"gimp xcf " + b"v999\x00" + b"\x00" * 44) is None
    assert detectar_tipo(_xcf(largura=0)) is None
    assert detectar_tipo(_xcf(altura=0)) is None
    assert detectar_tipo(_xcf(tipo=7)) is None
    assert detectar_tipo(b"texto comum sem assinatura alguma aqui") is None
