import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import catalogo
def test_arquivo_preparado_com_traversal_recusado():
    # contencao: traversal nunca sai de provas (contrato S-208)
    assert catalogo.arquivo_preparado({"arquivo_preparado":"../outra.pdf"})==catalogo.PROVAS_DIR/"outra.pdf"
    assert catalogo.arquivo_preparado({"arquivo_preparado":"..\\outra.pdf"})==catalogo.PROVAS_DIR/"outra.pdf"
    for nome in ("..",".",""):
        p=catalogo.arquivo_preparado({"arquivo_preparado":nome})
        assert p==catalogo.PROVAS_DIR, p
        assert not p.is_file(), (nome,p)
    ok=catalogo.arquivo_preparado({"arquivo_preparado":"fcc-2023.pdf"})
    assert ok.name=="fcc-2023.pdf"
def test_pdf_com_bom_ou_espaco_antes_aceito(monkeypatch=None):
    # _baixar valida inicio; aqui so a regra pura de cabecalho
    assert catalogo._eh_pdf(b"\xef\xbb\xbf%PDF-1.7 resto")
    assert catalogo._eh_pdf(b"  \n%PDF-1.7 resto")
    assert not catalogo._eh_pdf(b"<html>%PDF-1.7</html>")
