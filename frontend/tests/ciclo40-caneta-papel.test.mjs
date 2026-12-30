import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// tocar Caneta/Marca-texto/Sublinhar ativa na hora (nao so troca instrumento)
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "desenho"\)\}/);
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "marcador"\)\}/);
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "sublinhar"\)\}/);
assert.doesNotMatch(d, /onClick=\{\(\) => setInstrumento\("desenho"\)\}/);
// ciclo 47: selecionar cor semantica escreve com ela na barra fina
assert.match(d, /PALETA_SEMANTICA/);
assert.match(d, /aria-label=\{`Escrever de \$\{CORES\[cor\]\.nome\}`\}/);
// espessuras P/M/G na barra fina
assert.match(d, /aria-label="Espessura da caneta"/);
assert.match(d, /data-chip-espessura/);
assert.match(d, /\[\["P", 2\], \["M", 3\.5\], \["G", 6\]\]/);
// borracha + desfazer + refazer + Concluir na barra fina
assert.match(d, /data-borracha-na-lei/); assert.match(d, /data-chip-desfazer/);
assert.match(d, /data-chip-refazer/); assert.match(d, /data-barra-concluir/);
// desenho livre mouse/toque, sem selecionar texto
assert.match(d, /touchAction: captura \? "none"/);
assert.match(d, /userSelect: captura \? "none"/);
assert.match(d, /getSelection\(\)\?\.removeAllRanges\(\)/);
assert.match(d, /onPointerDown=\{aoDescer\} onPointerMove=\{aoMover\} onPointerUp=\{aoSoltar\}/);
// persiste por lei/conta: scope da superficie + loja por identidade
assert.match(d, /adicionarEspacial\(superficie, rotulo, "desenho", corAtiva/);
assert.match(d, /identidadeAtual/); assert.match(d, /conferirIdentidade\(\)/);
assert.match(sw, /bancoiq-app-v101/);
console.log("ciclo40 caneta papel ok");
