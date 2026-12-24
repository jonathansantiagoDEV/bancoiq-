"""S-138 (L2 da auditoria backend): mapa com emoji no nome -> 500.

arquivo_mapa montava Content-Disposition com o nome_original cru
(so tirava aspas/barra/CRLF). Cabecalho HTTP e codificado em
latin-1 pelo servidor: emoji (ou qualquer caractere fora do
latin-1, ex.: aspas curvas) estoura UnicodeEncodeError e o
download/visualizacao do mapa vira 500, embora o arquivo esteja
integro no banco.

Correcao: helper _content_disposition com filename ASCII de
reserva + filename* UTF-8 (RFC 5987), que preserva o nome real.
O pacote parcial nao importa app.main inteiro; o teste extrai o
helper via AST e executa so ele.
"""
import ast
from pathlib import Path
from urllib.parse import quote, unquote

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def _helper():
    arvore = ast.parse(MAIN.read_text(encoding="utf-8"))
    for no in arvore.body:
        if isinstance(no, ast.FunctionDef) and no.name == "_content_disposition":
            modulo = ast.Module(body=[no], type_ignores=[])
            espaco = {"quote": quote}
            exec(compile(modulo, str(MAIN), "exec"), espaco)
            return espaco["_content_disposition"]
    raise AssertionError("_content_disposition nao existe no main.py")


def test_emoji_e_fora_do_latin1_nao_estouram():
    montar = _helper()
    for nome in ("mapa 🕷️ constitucional.pdf", "revisão “final”.png",
                 "宪法 mapa.jpg", "mapa; rm.pdf"):
        cabecalho = montar(nome)
        cabecalho.encode("latin-1")  # nao pode estourar (era o 500)
        assert cabecalho.startswith("inline; filename=\"")
        assert "filename*=UTF-8''" in cabecalho
        codificado = cabecalho.split("filename*=UTF-8''", 1)[1]
        assert unquote(codificado) == nome


def test_reserva_ascii_e_limpeza():
    montar = _helper()
    cabecalho = montar('a"b\\c/d\r\ne.pdf')
    cabecalho.encode("latin-1")
    reserva = cabecalho.split('filename="', 1)[1].split('"', 1)[0]
    assert all(32 <= ord(c) < 127 for c in reserva)
    assert not any(c in reserva for c in '"\\/;')
    assert montar("") .encode("latin-1")
    assert 'filename="mapa"' in montar("")
    assert 'filename="mapa"' in montar(None)


def test_rota_usa_o_helper():
    fonte = MAIN.read_text(encoding="utf-8")
    assert '"Content-Disposition": _content_disposition(mapa.nome_original)' \
        in fonte
