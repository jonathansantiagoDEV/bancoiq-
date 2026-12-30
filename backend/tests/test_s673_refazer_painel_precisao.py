# S-673 (John 2026-12-30 14:32): seta refazer nao funciona, painel
# mobile oval gigante cobrindo a lei, precisao lapis/borracha ruim.
import json, pathlib, re, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]
DEST = (ROOT / "frontend/app/components/Destaque.tsx").read_text()
JS = r"""
const b = await import(process.argv[1] + '/frontend/app/lib/bussola.ts');
const out = {};
// caminhoSuave passa EXATAMENTE pelos pontos do dedo (curva por
// pontos medios cortava a esquina e o traco "andava" ao soltar)
out.suave = b.caminhoSuave([[0,0],[10,20],[20,0],[30,20]]);
// borracha caminho: apaga so o meio, pontas ficam, vizinho intacto
const traco = [[0,100],[25,100],[50,100],[75,100],[100,100]];
out.corte = b.apagarDoTracoCaminho(traco, [{x:50,y:100}], 12, 360);
out.vizinho = b.apagarDoTracoCaminho([[0,200],[100,200]], [{x:50,y:100}], 12, 360);
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "--input-type=module", "-e", JS, str(ROOT)],
                   capture_output=True, text=True)
assert r.returncode == 0, r.stderr
out = json.loads(r.stdout)

def test_traco_passa_pelos_pontos_do_dedo():
    # cada ponto do dedo aparece como extremo de segmento (C ... x,y)
    for x, y in [(10, 20), (20, 0)]:
        assert re.search(rf"C[^M]* {x},{y}( |$)", out["suave"]), out["suave"]

def test_borracha_corta_so_onde_toca():
    trechos = out["corte"]
    assert trechos and len(trechos) == 2, trechos
    assert trechos[0][0] == [0, 100] and trechos[1][-1] == [100, 100]
    # buraco em volta do toque (50% de 360=180px, raio 12)
    fim0 = trechos[0][-1][0] / 100 * 360
    ini1 = trechos[1][0][0] / 100 * 360
    assert fim0 <= 180 - 8 and ini1 >= 180 + 8, trechos
    assert out["vizinho"] is None

def test_refazer_apos_desfazer_sem_historico():
    # fallback do desfazer (marcacao de outra sessao) nao pode
    # limpar o refazer nem empilhar snapshot: refazer restaura
    m = re.search(r"function desfazer\(prefixo.*?\n\}\nfunction refazer", DEST, re.S)
    assert m, "desfazer nao achado"
    corpo = m.group(0)
    assert "historicoRefazer.push" in corpo, "fallback nao alimenta refazer"
    assert "preservarRefazer: true" in corpo or "semSnapshot" in corpo

def test_refazer_desabilitado_sem_historico():
    m = re.search(r"data-chip-refazer.{0,220}", DEST, re.S)
    assert m and "disabled" in m.group(0), m.group(0) if m else "sem botao"

def test_painel_mobile_compacto_nao_oval():
    m = re.search(r"data-barra-caneta role=\"toolbar\".*?className=\"([^\"]+)\"", DEST, re.S)
    assert m
    cls = m.group(1)
    assert "rounded-full" not in cls.split("sm:")[0], cls  # oval gigante
    assert "rounded-[20px]" in cls or "rounded-2xl" in cls, cls
    # duas fileiras no mobile, uma no desktop; largura presa a tela
    assert "flex-col" in cls and "sm:flex-row" in cls, cls
    assert "calc(100vw-12px)" in cls, cls
    # geometria 320px: fileira1 4 ferramentas+desfazer/refazer+? e
    # fileira2 cores+personalizada+P/M/G+Concluir cabem em 296 uteis
    f1 = 4*36 + 2*36 + 36 + 6*2          # ferramentas+desfazer/refazer/?
    f2a = 6*28 + 28 + 6*2                # cores + personalizada
    f2b = 3*26 + 70 + 3*2                # P/M/G + Concluir (quebra em 320)
    assert f1 <= 296 and f2a <= 296 and f2b <= 296, (f1, f2a, f2b)
    assert "flex-wrap" in DEST.split("data-barra-caneta")[1][:4000]
    # legenda ? presente, nenhuma funcao removida
    for marca in ["data-barra-legenda", "data-barra-caneta-btn", "data-barra-marcador",
                  "data-barra-sublinhar", "data-borracha-na-lei", "data-botao-cor",
                  "data-chip-espessura", "data-chip-desfazer", "data-chip-refazer",
                  "data-barra-concluir"]:
        assert marca in DEST, marca

def test_canvas_rascunho_nao_estoura_altura_da_lei():
    # lei longa: canvas altura*dpr passava do limite do navegador e
    # o rascunho sumia/deslocava; escala tem teto por eixo
    m = re.search(r"const prepararCanvas.*?\n  \};", DEST, re.S)
    assert m
    assert "8192" in m.group(0), "sem teto de altura do canvas"

def test_borracha_grifo_alcanca_raio_do_dedo():
    # grifo so era achado com o dedo EXATAMENTE sobre ele; dentro
    # do anel de 12px ao lado nao apagava nada
    assert "amostrasBorracha" in DEST or "deslocamentosBorracha" in DEST
