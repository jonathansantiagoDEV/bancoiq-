"""S-062: importacao nao pode descompactar/decodificar sem teto.

Antes: DOCX/ODT sao ZIP e o upload so tinha teto comprimido
(15/40 MB); _docx (python-docx/lxml) e _odt (z.read) expandiam o
conteudo inteiro na RAM — zip bomb de poucos MB virava GB e
derrubava o processo (Render 512 MB). Foto com dimensao declarada
gigante decodificava sem teto de pixels (PIL so barra > ~178 Mpx)
e pagina de PDF com mediabox gigante renderizava pixmap sem teto.
"""
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import ingestion  # noqa: E402

_DOCX_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:r><w:t>Questao um do arquivo.</w:t></w:r></w:p>{}</w:body></w:document>"
)
_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>"
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>'
)


def _docx(path: Path, enchimento: int = 0) -> Path:
    corpo = _DOCX_XML.format("<!--" + "x" * enchimento + "-->" if enchimento else "")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/document.xml", corpo)
    return path


def _odt(path: Path, enchimento: int = 0) -> Path:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content '
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
        "<office:body><office:text><text:p>Questao um do arquivo.</text:p>"
        + ("<!--" + "x" * enchimento + "-->" if enchimento else "")
        + "</office:text></office:body></office:document-content>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("content.xml", xml)
    return path


class _tetos:
    """Encolhe os tetos p/ o teste nao precisar alocar GB de verdade."""

    def __enter__(self):
        self.antes = (
            getattr(ingestion, "_MAX_ZIP_DESCOMPACTADO", None),
            getattr(ingestion, "_MAX_ZIP_ENTRADA", None),
            getattr(ingestion, "_MAX_PIXELS", None),
        )
        ingestion._MAX_ZIP_DESCOMPACTADO = 200_000
        ingestion._MAX_ZIP_ENTRADA = 100_000
        ingestion._MAX_PIXELS = 1_000_000
        return self

    def __exit__(self, *exc):
        for nome, valor in zip(
            ("_MAX_ZIP_DESCOMPACTADO", "_MAX_ZIP_ENTRADA", "_MAX_PIXELS"), self.antes
        ):
            if valor is None:
                vars(ingestion).pop(nome, None)
            else:
                setattr(ingestion, nome, valor)
        return False


def _espera_recusa(fn, rotulo):
    try:
        fn()
    except ValueError as exc:
        assert "grande" in str(exc).lower(), f"{rotulo}: erro sem explicacao: {exc}"
        return
    raise AssertionError(f"{rotulo}: arquivo-bomba foi aceito sem teto")


def test_docx_e_odt_legitimos_continuam_lendo():
    with tempfile.TemporaryDirectory() as d, _tetos():
        texto = ingestion.extract_text(_docx(Path(d) / "a.docx"), ".docx")
        assert "Questao um" in texto
        texto = ingestion.extract_text(_odt(Path(d) / "a.odt"), ".odt")
        assert "Questao um" in texto


def test_zip_bomb_docx_e_odt_recusado_antes_do_parse():
    with tempfile.TemporaryDirectory() as d, _tetos():
        # ~2 MB de XML repetido comprime p/ poucos KB: classico zip bomb.
        bomba_docx = _docx(Path(d) / "b.docx", enchimento=2_000_000)
        assert bomba_docx.stat().st_size < 50_000
        _espera_recusa(lambda: ingestion.extract_text(bomba_docx, ".docx"), "docx")
        bomba_odt = _odt(Path(d) / "b.odt", enchimento=2_000_000)
        assert bomba_odt.stat().st_size < 50_000
        _espera_recusa(lambda: ingestion.extract_text(bomba_odt, ".odt"), "odt")


def test_foto_gigante_recusada_antes_de_decodificar():
    from PIL import Image

    with tempfile.TemporaryDirectory() as d, _tetos():
        foto = Path(d) / "foto.png"
        Image.new("RGB", (2000, 2000), "white").save(foto)  # 4 Mpx > teto do teste
        _espera_recusa(lambda: ingestion.image_for_ai(foto), "image_for_ai")
        _espera_recusa(lambda: ingestion.extract_text(foto, ".png"), "extract_text foto")
        pequena = Path(d) / "pequena.png"
        Image.new("RGB", (100, 100), "white").save(pequena)
        dados, tipo = ingestion.image_for_ai(pequena)
        assert dados and tipo == "image/jpeg"


def test_pagina_pdf_gigante_renderiza_com_teto():
    import fitz
    from PIL import Image

    with tempfile.TemporaryDirectory() as d, _tetos():
        pdf = Path(d) / "gigante.pdf"
        doc = fitz.open()
        doc.new_page(width=5000, height=5000)  # mediabox absurdo
        doc.save(pdf)
        doc.close()
        imagens = ingestion.pdf_page_images(pdf, [0])
        img = Image.open(io.BytesIO(imagens[0][0]))
        assert img.size[0] * img.size[1] <= ingestion._MAX_PIXELS, img.size
