"""Lote S-063/S-064/S-065: entrada/saida sem teto (ritmo em lote).

S-063: selecao de artigos expande sem teto. A rota publica do banco
de ineditas aceita "1-400,401-800,..." repetido dentro do corpo de
2 MB e _parse_selection montava dezenas de milhares de chaves (e
partes, com comparacao quadratica em add_parte) antes de qualquer
teto — uma requisicao so prendia CPU/RAM do processo de 512 MB.

S-064: antiword (.doc legado) rodava com capture_output sem teto:
arquivo forjado fazia o subprocesso despejar GB na RAM.

S-065: limite nao numerico nas ferramentas MCP devolvia o erro cru
em ingles do int() ("invalid literal...") para a IA do aluno.
"""
import os
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import mcp_connector  # noqa: E402
from app.services import ingestion, questoes_geradas  # noqa: E402


# ---------------- S-063 ----------------

def test_s063_selecao_legitima_continua():
    chaves = questoes_geradas._parse_selection("5, 37, ADCT 10, 134")
    assert [c["num"] for c in chaves] == [5, 37, 10, 134]
    assert len(questoes_geradas._parse_selection("1-400")) == 400
    chaves = questoes_geradas._parse_selection("5 caput, 37 §6")
    assert chaves[0]["partes"][0]["kind"] == "caput"


def test_s063_intervalos_repetidos_recusados_com_erro_amigavel():
    selecao = ",".join(f"{i * 400 + 1}-{(i + 1) * 400}" for i in range(20))
    try:
        questoes_geradas._parse_selection(selecao)
    except ValueError as exc:
        assert "artigo" in str(exc).lower(), f"erro sem explicacao: {exc}"
        return
    raise AssertionError("selecao com 8000 artigos foi aceita sem teto")


def test_s063_partes_repetidas_recusadas():
    selecao = "5 " + " ".join(f"§{i}" for i in range(1, 4000))
    try:
        questoes_geradas._parse_selection(selecao)
    except ValueError as exc:
        assert "artigo" in str(exc).lower() or "trecho" in str(exc).lower(), exc
        return
    raise AssertionError("selecao com 3999 paragrafos foi aceita sem teto")


# ---------------- S-064 ----------------

def _antiword_falso(pasta: Path, saida: str) -> dict:
    bin_dir = pasta / "bin"
    bin_dir.mkdir()
    script = bin_dir / "antiword"
    script.write_text(
        "#!/bin/sh\n"
        f"python3 -c \"import sys; sys.stdout.write({saida!r})\"\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    return env


def test_s064_antiword_legitimo_continua():
    with tempfile.TemporaryDirectory() as d:
        pasta = Path(d)
        doc = pasta / "a.doc"
        doc.write_bytes(b"\x00" * 64)
        antes = os.environ.get("PATH")
        os.environ.update(_antiword_falso(pasta, "Questao um do arquivo.\n"))
        try:
            texto = ingestion._doc_legacy(doc)
        finally:
            if antes is None:
                os.environ.pop("PATH", None)
            else:
                os.environ["PATH"] = antes
        assert "Questao um" in texto


def test_s064_saida_gigante_do_antiword_nao_entra_na_ram():
    with tempfile.TemporaryDirectory() as d:
        pasta = Path(d)
        doc = pasta / "b.doc"
        # plano B (trechos legiveis do binario) tem marcador proprio
        doc.write_bytes(("Marcador do plano B neste documento. " * 10).encode("utf-16le"))
        teto_antes = getattr(ingestion, "_MAX_ANTIWORD_SAIDA", None)
        ingestion._MAX_ANTIWORD_SAIDA = 100_000
        antes = os.environ.get("PATH")
        os.environ.update(_antiword_falso(pasta, "x" * 2_000_000))
        try:
            texto = ingestion._doc_legacy(doc)
        finally:
            if antes is None:
                os.environ.pop("PATH", None)
            else:
                os.environ["PATH"] = antes
            if teto_antes is None:
                vars(ingestion).pop("_MAX_ANTIWORD_SAIDA", None)
            else:
                ingestion._MAX_ANTIWORD_SAIDA = teto_antes
        assert len(texto) < 500_000, f"saida sem teto entrou inteira: {len(texto)}"
        assert "Marcador do plano B" in texto


# ---------------- S-065 ----------------

def test_s065_limite_nao_numerico_erro_amigavel():
    for fn, args in (
        (mcp_connector._ferramenta_erros, {"limite": "dez"}),
        (mcp_connector._ferramenta_questoes, {"limite": "dez"}),
        (mcp_connector._ferramenta_erros, {"limite": [10]}),
        (mcp_connector._ferramenta_erros, {"limite": True}),
    ):
        try:
            fn(None, None, args)
        except ValueError as exc:
            msg = str(exc).lower()
            assert "limite" in msg, f"erro sem explicar o limite: {exc}"
            assert "invalid literal" not in msg, f"erro cru do int(): {exc}"
        else:
            raise AssertionError(f"limite invalido aceito: {args}")
