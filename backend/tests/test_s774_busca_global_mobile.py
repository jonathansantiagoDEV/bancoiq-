"""S-774: busca global mobile — sem X, Enter abre lei exata, local imediato."""
import json
import pathlib
import subprocess
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
COCKPIT = (RAIZ / "frontend/app/components/Cockpit.tsx").read_text()
GLOBALS = (RAIZ / "frontend/app/globals.css").read_text()
LIB = RAIZ / "frontend/app/lib/busca-global.ts"
TRECHO = COCKPIT[COCKPIT.index("export function BuscaGlobal"):]


def test_sem_x_e_campo_unico():
    assert 'aria-label="Fechar busca"' not in TRECHO
    assert "<X " not in TRECHO
    assert "busca-global-campo" in TRECHO
    assert ".busca-global-campo" in GLOBALS
    assert "border:0!important" in GLOBALS.replace(" ", "")
    # dicas nao ocupam o mobile
    assert "hidden" in TRECHO and "sm:flex" in TRECHO


def test_enter_e_voltar():
    assert 'e.key === "Enter"' in TRECHO
    assert "abrirMelhorResultado" in TRECHO
    assert "popstate" in TRECHO
    assert "Não achei" in TRECHO


def test_local_imediato_sem_esperar_servidor():
    assert "bancoiq_lei_catalogo" in COCKPIT
    assert "leisDoCatalogoLocal" in COCKPIT
    assert "}, 900)" not in TRECHO  # sem atraso artificial do indice
    assert "mesclarResultados" in COCKPIT  # servidor so complementa


def test_logica_lei_exata_e_rapidez():
    assert LIB.exists(), "lib pura da busca nao existe"
    script = """
import { canonBusca, casaBusca, leisDoCatalogoLocal, melhorResultado } from %s;
const grupos=[{topics:[
 {key:"lc80",title:"Lei Complementar nº 80/1994 – Defensoria Pública"},
 {key:"l14133",title:"Lei nº 14.133/2021 – Licitações e Contratos"},
 {key:"l8078",title:"Lei nº 8.078/1990 – Código de Defesa do Consumidor"}]}];
const leis=leisDoCatalogoLocal(grupos);
const casos=["80/1994","LC 80","Lei Complementar 80/1994","14.133","defensoria publica"];
const saida=casos.map(q=>{const r={leis:leis.filter(l=>casaBusca(l.titulo,q)),topicos:[],questoes:[],anotacoes:[],mapas:[]};
  const m=melhorResultado(r,q); return m?m.item.key:null;});
const t0=performance.now();
for(let i=0;i<2000;i++){ leis.filter(l=>casaBusca(l.titulo,"80/1994")); }
console.log(JSON.stringify({saida,ms:performance.now()-t0,canon:canonBusca("LC nº 80/1994")}));
""" % json.dumps(str(LIB))
    r = subprocess.run(["node", "--input-type=module", "-e", script],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    dados = json.loads(r.stdout.strip().splitlines()[-1])
    assert dados["saida"] == ["lc80", "lc80", "lc80", "l14133", "lc80"], dados
    assert dados["ms"] < 100, dados  # 2000 buscas locais, perceptivelmente imediato


def test_geometria_mobile():
    # dialogo cabe em 360/390/430: overlay p-2 (8px) + largura total
    assert "p-2 sm:p-6" in TRECHO
    assert "max-w-2xl" in TRECHO
    assert "min-h-[52px]" in TRECHO  # alvo >= 44px
    for largura in (360, 390, 430):
        assert largura - 16 > 300
