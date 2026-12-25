"""S-243 GRAVE: marcador de completude da lei seca era substring pura.

- CF: marcador "Art. 250" (fim do corpo) passava em cópia cortada sem
  o ADCT inteiro — tratada como completa, nunca baixava de novo.
- Decreto 6.949: marcador "Artigo 18" existe na Convenção (art. 18)
  bem antes do Protocolo Facultativo — cópia sem o Protocolo passava.
- Marcador curto casava prefixo de artigo maior: "Art. 25" dentro de
  "Art. 250", "Art. 4" dentro de "Art. 40", "Artigo XXX" em "XXXI".
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import lei_seca  # noqa: E402


def test_cf_sem_adct_nao_passa_como_completa():
    for key in ("cf88", "cf88-b"):
        entry = lei_seca.find_entry(key)
        cortada = "Art. 1º texto\nArt. 250. Os Municípios poderão constituir guardas."
        assert not lei_seca.marker_present(entry["marker"], cortada), key
        completa = (cortada + "\nATO DAS DISPOSIÇÕES CONSTITUCIONAIS "
                    "TRANSITÓRIAS\nArt. 137. Os saldos financeiros dos "
                    "recursos transferidos pelo Fundo Nacional de Saúde")
        assert lei_seca.marker_present(entry["marker"], completa), key


def test_d6949_sem_protocolo_nao_passa_como_completo():
    entry = lei_seca.find_entry("d6949")
    # Artigo 18 da Convenção (liberdade de movimentação), sem Protocolo
    cortada = ("Artigo 18\nLiberdade de movimentação e nacionalidade\n"
               "Artigo 50\nEntrada em vigor")
    assert not lei_seca.marker_present(entry["marker"], cortada)
    completa = (cortada + "\nPROTOCOLO FACULTATIVO\nArtigo 18\n"
                "Os textos em árabe, chinês, espanhol, francês, inglês "
                "e russo e do presente Protocolo serão igualmente autênticos.")
    assert lei_seca.marker_present(entry["marker"], completa)


def test_marcador_curto_nao_casa_prefixo_de_artigo_maior():
    assert not lei_seca.marker_present("Art. 25", "Art. 250. texto")
    assert not lei_seca.marker_present("Art. 4", "Art. 40. texto")
    assert not lei_seca.marker_present("Artigo XXX", "Artigo XXXI texto")
    assert not lei_seca.marker_present("ARTIGO 53", "ARTIGO 530 texto")
    # artigo final de verdade continua passando (ponto, ordinal, hífen)
    assert lei_seca.marker_present("Art. 25", "Art. 25. Esta Lei entra em vigor")
    assert lei_seca.marker_present("Art. 4", "Art. 4º Esta Lei entra em vigor")
    assert lei_seca.marker_present("Art. 149. Revogam",
                                   "Art. 149. Revogam-se as disposições")
    assert lei_seca.marker_present("Artigo XXX", "Artigo XXX\nToda pessoa")
