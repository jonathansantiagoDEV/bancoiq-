"""S-357: enunciado generico/curto do catalogo contido em qualquer
questao do mesmo orgao/ano/nivel casava em _casa (contencao frouxa)
e o comentario oficial de outra questao era colado nela. Idem o
inverso: enunciado curto/generico da questao contido no item longo.
Exato e quase exato (cabecalho colado, trecho longo) seguem casando."""
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import comentarios_oficiais as co

LONGO = ("Considerando o regime juridico dos servidores publicos "
         "estaduais e as normas de provimento de cargos efetivos "
         "previstas na legislacao vigente, assinale a alternativa "
         "correta sobre a nomeacao para cargo em comissao.")


def _q(statement, correta="presuncao de legitimidade dos atos"):
    return SimpleNamespace(
        fonte="oficial_fcc", orgao="TJMA", year=2019, nivel="medio",
        statement=statement, option_a="x", option_b="y",
        option_c=correta, option_d="z", option_e="w",
        correct_option="C")


def _item(enunciado, correta="presuncao de legitimidade dos atos"):
    return dict(orgao="TJMA", ano=2019, nivel="medio",
                enunciado=enunciado, alts={"C": correta}, gab="C",
                comentario="comentario real de outra questao")


def test_generico_curto_contido_nao_casa():
    # item generico contido no enunciado longo de outra questao
    assert co._casa(_item("Assinale a alternativa correta."),
                    _q(LONGO)) is False
    assert co._casa(
        _item("Assinale a alternativa correta sobre o tema tratado."),
        _q(LONGO)) is False
    # inverso: questao generica/curta contida no item longo
    assert co._casa(_item(LONGO),
                    _q("Assinale a alternativa correta.")) is False


def test_exato_curto_e_quase_exato_seguem_casando():
    # exato, mesmo curto/especifico, continua casando
    assert co._casa(_item("Arquivistica e"), _q("Arquivistica e")) is True
    enun = "Assinale a alternativa correta sobre atos administrativos."
    assert co._casa(_item(enun), _q(enun)) is True
    # cabecalho disciplina/assunto colado no inicio do importado
    assert co._casa(_item(LONGO),
                    _q("Direito Administrativo - Atos " + LONGO)) is True
    # quase exato curto: cabecalho curto colado, proporcao alta
    assert co._casa(_item(enun),
                    _q("Atos administrativos " + enun)) is True
