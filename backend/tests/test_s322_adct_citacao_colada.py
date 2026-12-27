"""S-322: ADCT detectado por "adct" solto na janela de 60 chars
depois da citacao: "art. 5, conforme o ADCT, ..." marcava artigo
da CF como ADCT e rejeitava questao valida do trecho selecionado
(fail-closed errado). Correcao: ADCT so colado a citacao — antes
imediato ("ADCT, art. 10") ou logo depois ("art. 10 do ADCT",
"art. 10 das Disposicoes Constitucionais Transitorias").
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.questoes_geradas import _citacoes


def _adct(texto):
    citas = _citacoes(texto)
    assert citas, texto
    return citas[0]["adct"]


def test_adct_solto_na_frase_nao_marca_cf():
    assert _adct("Conforme o art. 5, e o ADCT dispoe sobre o tema.") is False
    assert _adct("O art. 37, conforme o ADCT, trata da transicao.") is False


def test_adct_colado_marca():
    assert _adct("Nos termos do art. 10 do ADCT, fica assegurado.") is True
    assert _adct("O ADCT, art. 10, assegura o direito.") is True
    assert _adct("Art. 10 das Disposições Constitucionais "
                 "Transitórias assegura.") is True
    assert _adct("art. 10 do Ato das Disposições Constitucionais "
                 "Transitórias") is True


def test_cf_sem_adct_segue_cf():
    assert _adct("O art. 5 assegura a igualdade.") is False
