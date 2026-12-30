import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// tocar Caneta/Marca-texto/Sublinhar ativa na hora (nao so troca instrumento)
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "desenho"\)\}/);
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "marcador"\)\}/);
assert.match(d, /onClick=\{\(\) => ativarMarcarNaLei\(corAtiva, "sublinhar"\)\}/);
assert.doesNotMatch(d, /onClick=\{\(\) => setInstrumento\("desenho"\)\}/);
// selecionar cor escreve com ela; paleta completa visivel
assert.match(d, /Paleta completa: tocar numa cor ja escreve com ela/);
assert.match(d, /aria-label=\{`Escrever de \$\{info\.nome\}`\}/);
// espessuras visiveis no painel e no chip
assert.match(d, /aria-label="Espessura da caneta"/);
assert.match(d, /data-chip-espessura/);
assert.match(d, /\[2, 3\.5, 6\]\.map/);
// borracha + desfazer + sair no chip
assert.match(d, /data-chip-borracha/); assert.match(d, /data-chip-desfazer/);
assert.match(d, /aria-label="Sair do modo marcar"/);
// desenho livre mouse/toque, sem selecionar texto
assert.match(d, /touchAction: captura \? "none"/);
assert.match(d, /userSelect: captura \? "none"/);
assert.match(d, /getSelection\(\)\?\.removeAllRanges\(\)/);
assert.match(d, /onPointerDown=\{aoDescer\} onPointerMove=\{aoMover\} onPointerUp=\{aoSoltar\}/);
// persiste por lei/conta: scope da superficie + loja por identidade
assert.match(d, /adicionarEspacial\(superficie, rotulo, "desenho", corAtiva/);
assert.match(d, /identidadeAtual/); assert.match(d, /conferirIdentidade\(\)/);
assert.match(sw, /bancoiq-app-v100/);
console.log("ciclo40 caneta papel ok");
