"""S-760: explicacao de questao gerada que cita a POSICAO da
alternativa ("a quarta alternativa reproduz o caput", "a ultima
opcao", "4a alternativa") tambem so continua certa na ordem
original: o _balancear embaralha as letras e a posicao passa a
ser outra. So a letra era detectada (S-584 em diante); a forma
ordinal ja era tratada no banco do Spider (S-749). Ordinal de
outra coisa ("quarta hipotese do artigo") segue prosa valida."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s760.db")

from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {L: f"texto distinto da opcao {L} bem longo aqui"
         for L in "ABCDE"}


def test_posicao_ordinal_rejeita_explicacao():
    for explicacao in (
            "A quarta alternativa reproduz o caput do art. 5o, "
            "sem trocar o sujeito da norma.",
            "A 4ª alternativa reproduz o caput do art. 5o.",
            "A última opção reproduz o caput do art. 5o.",
            "O quarto item reproduz o caput do art. 5o.",
            "A primeira assertiva reproduz o caput do art. 5o."):
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), \
            explicacao


def test_prosa_sem_posicao_segue_coerente():
    assert _explicacao_coerente(
        "O caput do art. 5o garante a igualdade de todos perante "
        "a lei, sem distincao de qualquer natureza.", _OPTS, "D")
    # ordinal de outra coisa (hipotese do artigo) nao e posicao
    assert _explicacao_coerente(
        "A quarta hipotese do art. 5o trata da igualdade formal "
        "perante a lei brasileira vigente.", _OPTS, "D")
