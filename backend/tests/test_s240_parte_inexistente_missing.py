"""S-240: parte pedida que nao existe no texto ("5 § 99",
"5 inciso IX" sem esse inciso) entrava em labels como
encontrada e missing vinha vazio: selecao mista gerava so do
resto fingindo que o trecho pedido entrou, e o pedido Spider
enfileirava labels/missing mentindo. Agora a parte que falta
vai para missing e o rotulo so traz o que foi achado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.questoes_geradas import extract_selected  # noqa: E402

LEI = ("Art. 5º Caput cinco.\n"
       "I - inciso um;\n"
       "II - inciso dois.\n"
       "§ 1º Paragrafo um.\n"
       "Art. 6º Caput seis.\n")


def test_parte_inexistente_vai_para_missing():
    trecho, labels, missing = extract_selected(LEI, "5 § 99")
    assert trecho == ""
    assert labels == []
    assert missing == ["art. 5º, § 99º"]


def test_mista_rotulo_so_do_achado_e_missing_do_resto():
    trecho, labels, missing = extract_selected(LEI, "5 § 1, 5 § 99, 6")
    assert "Paragrafo um" in trecho and "Caput seis" in trecho
    assert labels == ["art. 5º, § 1º", "art. 6º"]
    assert missing == ["art. 5º, § 99º"]


def test_inciso_inexistente_e_artigo_inexistente():
    trecho, labels, missing = extract_selected(LEI, "5 IX, 99")
    assert trecho == ""
    assert labels == []
    assert missing == ["art. 5º, IX", "art. 99"]


def test_selecao_valida_intacta():
    trecho, labels, missing = extract_selected(LEI, "5 I-II, 6")
    assert "inciso um" in trecho and "inciso dois" in trecho
    assert labels == ["art. 5º, I, II", "art. 6º"]
    assert missing == []
    trecho, labels, missing = extract_selected(LEI, "5")
    assert "Caput cinco" in trecho and labels == ["art. 5º"]
    assert missing == []
