"""S-772: HEIF/HEIC com brand multiview/escalavel (heim, heis,
hevm, hevs -- brands registradas do ISO 23008-12, geradas por
encoders de foto 3D/escalavel) era recusado como mapa: so
heic/heix/hevc/hevx casavam. Brand desconhecida segue recusada."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s772.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def _ftyp(brand: bytes) -> bytes:
    return (b"\x00\x00\x00\x18ftyp" + brand
            + b"\x00\x00\x00\x00" + brand + b"mif1")


def test_brands_heic_multiview_escalavel_aceitas():
    for brand in (b"heim", b"heis", b"hevm", b"hevs"):
        assert detectar_tipo(_ftyp(brand)) == "image/heic", brand
    # controles: brands ja aceitas intactas
    assert detectar_tipo(_ftyp(b"heic")) == "image/heic"
    assert detectar_tipo(_ftyp(b"mif1")) == "image/heif"
    assert detectar_tipo(_ftyp(b"avif")) == "image/avif"


def test_brand_desconhecida_segue_recusada():
    assert detectar_tipo(_ftyp(b"isom")) is None
    assert detectar_tipo(_ftyp(b"mp42")) is None
