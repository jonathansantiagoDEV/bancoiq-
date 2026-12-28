"""S-345: selecao 'paragrafo + inciso + alinea' trazia a alinea
homonima de outro paragrafo: o encadeamento perdia o paragrafo
(pai da alinea virava so o inciso, que se repete entre paragrafos)."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import questoes_geradas as qg

LEI = ("Art. 5 Caput cinco.\n"
       "§ 1 Paragrafo um:\n"
       "I - inciso um do par um:\n"
       "a) alinea a do inciso um par um;\n"
       "§ 2 Paragrafo dois:\n"
       "I - inciso um do par dois:\n"
       "a) alinea a do inciso um par dois;\n"
       "Art. 6 Caput seis.\n")


def test_alinea_so_do_paragrafo_selecionado():
    trecho, labels, faltantes = qg.extract_selected(LEI, "5 § 2 inciso I alinea a")
    assert not faltantes, (labels, faltantes)
    assert "alinea a do inciso um par dois" in trecho, trecho
    assert "par um" not in trecho, trecho
    assert "§ 2" in labels[0], labels


def test_inciso_so_do_paragrafo_selecionado():
    trecho, labels, faltantes = qg.extract_selected(LEI, "5 § 1 inciso I")
    assert not faltantes, (labels, faltantes)
    assert "inciso um do par um" in trecho, trecho
    assert "par dois" not in trecho, trecho
