"""S-799: HEIF/AVIF com brand maior generica (mif1) e a brand
do codec so na lista de compativeis do ftyp ("mif1" maior,
"avif"/"heic" compativel -- forma comum de encoder AVIF/HEIC)
era guardado como HEIF generico: so a brand maior era lida e
o tipo servido nao era o do conteudo. Brand maior especifica
segue vencendo e brand desconhecida segue recusada.
"""
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.mapas import detectar_tipo  # noqa: E402


def _ftyp(maior: bytes, compativeis: list[bytes]) -> bytes:
    corpo = b"ftyp" + maior + b"\x00\x00\x00\x00" + b"".join(compativeis)
    return struct.pack(">I", len(corpo) + 4) + corpo + b"\x00" * 8


def test_brand_do_codec_na_compativel_define_o_tipo():
    assert detectar_tipo(_ftyp(b"mif1", [b"mif1", b"avif"])) == "image/avif"
    assert detectar_tipo(_ftyp(b"mif1", [b"mif1", b"avis"])) == "image/avif"
    assert detectar_tipo(_ftyp(b"mif1", [b"mif1", b"heic"])) == "image/heic"
    assert detectar_tipo(_ftyp(b"msf1", [b"msf1", b"heim"])) == "image/heic"
    # controles: generica sem codec segue HEIF, maior especifica vence
    assert detectar_tipo(_ftyp(b"mif1", [b"mif1", b"mif2"])) == "image/heif"
    assert detectar_tipo(_ftyp(b"avif", [b"avif", b"mif1"])) == "image/avif"
    assert detectar_tipo(_ftyp(b"heic", [b"heic", b"mif1"])) == "image/heic"


def test_brand_desconhecida_segue_recusada():
    # mif1 so na compativel nao transforma video em imagem
    assert detectar_tipo(_ftyp(b"isom", [b"isom", b"mif1"])) is None
    assert detectar_tipo(_ftyp(b"mp42", [b"mp42", b"isom"])) is None
