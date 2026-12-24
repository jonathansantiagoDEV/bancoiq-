"""S-133: tetos nos campos de entrada restantes sem teto no schema.

Handlers ja limitam depois (aluno regex 8-64, tema em lista, nome
truncado em 80, foto recusada >400 mil com mensagem amigavel,
sessao client_id/disciplina/topico truncados no servico, url da
lei passa por allowlist de host); sem teto, texto gigante era
normalizado/consultado inteiro antes dessas recusas. Tetos
generosos acima do uso real; foto 500 mil preserva a mensagem
amigavel do handler entre 400 e 500 mil. content da lei fica
sem teto de proposito: texto oficial inteiro, rota so admin.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import (LegalSource, PreferenciasIn, ReivindicarIn,
                         SessaoEstudoEncerrarIn, SessaoEstudoIniciarIn)


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_gigantes_recusados():
    assert _recusado(lambda: ReivindicarIn(aluno="x" * 65))
    assert _recusado(lambda: PreferenciasIn(tema="x" * 33))
    assert _recusado(lambda: PreferenciasIn(nome="x" * 1001))
    assert _recusado(lambda: PreferenciasIn(foto="x" * 500_001))
    assert _recusado(lambda: SessaoEstudoIniciarIn(client_id="x" * 129))
    assert _recusado(lambda: SessaoEstudoIniciarIn(tipo="x" * 33))
    assert _recusado(lambda: SessaoEstudoIniciarIn(disciplina="x" * 501))
    assert _recusado(lambda: SessaoEstudoIniciarIn(topico="x" * 501))
    assert _recusado(lambda: SessaoEstudoIniciarIn(iniciado_em="x" * 65))
    assert _recusado(lambda: SessaoEstudoEncerrarIn(encerrado_em="x" * 65))
    assert _recusado(lambda: LegalSource(url="x" * 2049))


def test_legitimo_passa():
    assert ReivindicarIn(aluno="a" * 32).aluno == "a" * 32
    assert PreferenciasIn(tema="automatico", nome="John",
                          foto="data:image/jpeg;base64,abc").nome == "John"
    assert PreferenciasIn(foto="x" * 450_000).foto  # handler recusa c/ msg
    s = SessaoEstudoIniciarIn(client_id="c" * 36, tipo="cronometro",
                              disciplina="Direito Administrativo",
                              topico="Atos administrativos",
                              iniciado_em="2026-12-23T22:38:00-03:00")
    assert s.disciplina == "Direito Administrativo"
    assert SessaoEstudoEncerrarIn(
        encerrado_em="2026-12-23T23:38:00-03:00").encerrado_em
    assert LegalSource(url="https://www.planalto.gov.br/lei",
                       content="x" * 100_000).content
