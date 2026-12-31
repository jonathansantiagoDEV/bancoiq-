"""S-787: BigTIFF (variante TIFF de 64 bits, magic 43 em vez de
42, com tamanho de offset 8 no cabecalho) era recusado como
mapa: so o TIFF classico (II*\\0 / MM\\0*) casava a assinatura.
Cabecalho BigTIFF com tamanho de offset errado segue recusado.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.mapas import detectar_tipo  # noqa: E402

# cabecalho BigTIFF de 16 bytes: ordem, magic 43, offset de 8
# bytes, reservado zerado, offset do primeiro IFD (8 bytes)
_LE = b"II+\x00\x08\x00\x00\x00" + b"\x10\x00\x00\x00\x00\x00\x00\x00"
_BE = b"MM\x00+\x00\x08\x00\x00" + b"\x00\x00\x00\x00\x00\x00\x00\x10"


def test_bigtiff_aceito_como_tiff():
    assert detectar_tipo(_LE) == "image/tiff"
    assert detectar_tipo(_BE) == "image/tiff"
    # controles: TIFF classico intacto
    assert detectar_tipo(b"II*\x00\x08\x00\x00\x00\x00\x00\x00\x00") \
        == "image/tiff"
    assert detectar_tipo(b"MM\x00*\x00\x00\x00\x08\x00\x00\x00\x00") \
        == "image/tiff"


def test_bigtiff_cabecalho_errado_segue_recusado():
    # tamanho de offset diferente de 8 nao e BigTIFF valido
    assert detectar_tipo(b"II+\x00\x04\x00\x00\x00"
                         b"\x10\x00\x00\x00\x00\x00\x00\x00") is None
    assert detectar_tipo(b"MM\x00+\x00\x04\x00\x00"
                         b"\x00\x00\x00\x00\x00\x00\x00\x10") is None
    # magic 43 sem o resto do cabecalho de 16 bytes tambem nao
    assert detectar_tipo(b"II+\x00\x08\x00\x00\x00\x00\x00\x00\x00") is None
