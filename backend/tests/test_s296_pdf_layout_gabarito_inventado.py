import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import pdf_layout as pl

def test_artigo_e_conjuncao_nao_viram_gabarito():
    assert pl._answer_of([], "Confira o gabarito a seguir, com comentarios.", 5) is None
    assert pl._answer_of([], "A alternativa e a justificativa estao abaixo.", 5) is None
    assert pl._answer_of([], "A letra e o espirito da lei foram analisados.", 5) is None
    assert pl._answer_of([], "Veja a alternativa a ser marcada no cartao.", 5) is None

def test_formas_explicitas_continuam_valendo():
    assert pl._answer_of([], "Gabarito: C", 5) == "C"
    assert pl._answer_of([], "A alternativa correta e a C.", 5) == "C"
    assert pl._answer_of([], "A alternativa correta é a (D).", 5) == "D"
    assert pl._answer_of([], "Gabarito (B)", 5) == "B"
    assert pl._answer_of([], "letra E", 5) == "E"
