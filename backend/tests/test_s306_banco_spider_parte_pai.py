"""S-306: _parte_bate ignorava o pai da parte pedida — alinea a do
paragrafo 2 casava etiqueta sem pai, indistinguivel da do
paragrafo 1. Com pai pedido e etiqueta sem pai igual, nao bate."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import banco_spider as bs

def test_alinea_com_pai_nao_casa_etiqueta_sem_pai():
    partes = bs._parse_selection("5 § 2 alinea a")[0]["partes"]
    assert bs._parte_bate({"kind": "alinea", "id": "a"}, partes) is False
    assert bs._parte_bate({"kind": "alinea", "id": "a", "pai": "1"}, partes) is False
    assert bs._parte_bate({"kind": "alinea", "id": "a", "pai": "2"}, partes) is True

def test_sem_pai_pedido_comportamento_atual():
    partes = bs._parse_selection("5 I")[0]["partes"]
    assert bs._parte_bate({"kind": "inciso", "id": "I"}, partes) is True
    assert bs._parte_bate({"kind": "inciso", "id": "II"}, partes) is False
    assert bs._parte_bate({"kind": "inciso", "id": "I"}, None) is True
