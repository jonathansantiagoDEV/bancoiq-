"""S-770: explicacao de questao gerada que cita a posicao NUMERICA
da alternativa ("alternativa 4", "alternativa nº 4", "opcao de
numero 4") tambem so continua certa na ordem original: o
_balancear embaralha e a posicao passa a ser outra. A forma
ordinal ("quarta alternativa", S-760) era detectada; a numerica
passava. Prosa sem posicao segue coerente."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s770.db")

from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {L: f"texto distinto da opcao {L} bem longo aqui"
         for L in "ABCDE"}


def test_posicao_numerica_rejeita_explicacao():
    for explicacao in (
            "A alternativa 4 reproduz o caput do art. 5o, sem "
            "trocar o sujeito da norma prevista.",
            "A alternativa nº 4 reproduz o caput do art. 5o.",
            "A opção de número 4 reproduz o caput do art. 5o.",
            "O item nº 4 reproduz o caput do art. 5o.",
            "A assertiva numero 2 reproduz o caput do art. 5o."):
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), \
            explicacao


def test_prosa_sem_posicao_segue_coerente():
    assert _explicacao_coerente(
        "O caput do art. 5o garante a igualdade de todos perante "
        "a lei, sem distincao de qualquer natureza.", _OPTS, "D")
    # numero de outra coisa (artigo/prazo) nao e posicao
    assert _explicacao_coerente(
        "O art. 5o, no prazo de 4 dias, garante a igualdade de "
        "todos perante a lei brasileira vigente.", _OPTS, "D")
    assert _explicacao_coerente(
        "A alternativa correta reproduz o caput do art. 5o, "
        "sem trocar o sujeito da norma prevista.", _OPTS, "D")
