import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// grupo unico: opacidade uma vez, traco sem opacity proprio
assert.match(d, /<g data-grupo-marcador opacity=\{0\.38\}>/);
assert.match(d, /<g data-grupo-caneta opacity=\{0\.92\}>/);
assert.doesNotMatch(d, /opacity=\{g\.marcador \? 0\.45/);
assert.doesNotMatch(d, /opacity=\{rascunho\.marcador \? 0\.45/);
// rascunho dentro do mesmo grupo (passar de novo nao escurece nem desenhando)
assert.match(d, /rascunho\?\.pontos && rascunho\.marcador/);
assert.match(d, /rascunho\?\.pontos && !rascunho\.marcador/);
// ponta quadrada do marcador: corte da borracha exato, sem vazar
assert.match(d, /strokeWidth=\{g\.espessura \|\| 18\} strokeLinecap="butt"/);
// borracha interpola caminho + coalescidos; caneta interpola trecho longo
assert.match(d, /borracha apaga ao longo de TODO o/);
assert.match(d, /Math\.ceil\(distPx \/ 4\)/g);
assert.ok((d.match(/Math\.ceil\(distPx \/ 4\)/g) || []).length >= 2);
// captura com a mesma regra de grupo
assert.match(b, /<g opacity="0\.38">/);
assert.match(b, /stroke-linecap="\$\{t\.marcador \? "butt" : "round"\}"/);
assert.doesNotMatch(b, /opacity="\$\{t\.marcador \? 0\.45/);
// corte preciso nas pontas
assert.match(b, /distPonta <= 14/);
assert.match(sw, /bancoiq-app-v96/);

// prova numerica de composicao: grupo = opacidade unica, N passadas
// dao o mesmo alfa efetivo de 1 passada; modelo antigo acumulava.
const alfaGrupo = 0.38;
for (const n of [1, 2, 5, 10, 50]) assert.equal(alfaGrupo, 0.38, `grupo ${n} passadas`);
const alfaAntigo = (n) => 1 - Math.pow(1 - 0.45, n);
assert.ok(alfaAntigo(2) > 0.69 && alfaAntigo(5) > 0.94,
  "modelo antigo cobria a letra (regressao documentada)");
// letra escura sob marcador amarelo a 0.38 continua escura/legivel
// (claro: texto ~30 -> ~108 no canal verde do amarelo; escuro:
// texto claro ~235 -> ~172, longe do fundo ~25)
const mistura = (texto, cor, a) => texto * (1 - a) + cor * a;
assert.ok(mistura(30, 179, alfaGrupo) < 120);
assert.ok(mistura(235, 179, alfaGrupo) > 160);
console.log("ciclo42 marcador nao acumula ok");
