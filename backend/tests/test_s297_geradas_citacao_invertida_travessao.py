import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import questoes_geradas as qg

def test_parte_antes_do_artigo_e_reconhecida():
    assert qg._citacoes("O § 6º do art. 37 trata.")[0]["paragrafo"] == "6"
    assert qg._citacoes("O parágrafo 6º do art. 37 trata.")[0]["paragrafo"] == "6"
    assert qg._citacoes("O inciso III do art. 5 trata.")[0]["inciso"] == "III"
    assert qg._citacoes("A alínea a do art. 5 trata.")[0]["alinea"] == "a"
    assert qg._citacoes("O caput do art. 37 trata.")[0]["caput"] is True

def test_travessao_nao_vira_sufixo():
    assert qg._citacoes("O art. 37 - a administração obedecerá.")[0]["suffix"] == ""
    assert qg._citacoes("O art. 37 - se aplica ao caso.")[0]["suffix"] == ""
    assert qg._citacoes("O art. 103-A trata de súmula.")[0]["suffix"] == "A"
