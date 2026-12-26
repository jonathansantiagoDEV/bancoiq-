import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace
from app.services import comentarios_oficiais as co
def _q(correta):
    return SimpleNamespace(fonte="oficial_fcc",orgao="TJMA",year=2019,nivel="medio",
      statement="Assinale a alternativa correta sobre o tema tratado na questao.",
      option_a="x",option_b="y",option_c=correta,option_d="z",option_e="w",correct_option="C")
def _item(correta):
    return dict(orgao="TJMA",ano=2019,nivel="medio",
      enunciado="Assinale a alternativa correta sobre o tema tratado na questao.",
      alts={"C":correta},gab="C",comentario="c")
def test_curta_contida_nao_casa():
    assert co._casa(_item("I."),_q("II.")) is False
    assert co._casa(_item("Nao"),_q("Nao e permitido em hipotese alguma")) is False
def test_igual_e_corte_longo_seguem():
    assert co._casa(_item("II."),_q("II.")) is True
    assert co._casa(_item("presuncao de legitimidade dos atos"),
                     _q("presuncao de legitimidade dos atos administrativos")) is True
