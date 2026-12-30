import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
const { apagarDoTraco, apagarDoTracoCaminho } =
  await import(new URL("../app/lib/bussola.ts", import.meta.url));

// incremental: trabalho 1x por gesto, corte por caminho 1 passada,
// snapshot 1x, persistencia so no fim, caches de rect/render
assert.match(d, /trabalhoBorrachaRef/);
assert.match(d, /montada 1x por gesto/);
assert.match(d, /apagarDoTracoCaminho\(ajustados, caminho, 12, largura\)/);
assert.match(d, /snapshot 1x por gesto/);
assert.match(d, /persistencia so no fim do gesto/);
assert.match(d, /adiarPersistencia: true/);
assert.match(d, /cacheRectsMark/);
assert.match(d, /cacheRenderRef/);
assert.match(d, /amostrar o caminho a cada ~8px/);
assert.doesNotMatch(d, /ultimoPersistirRef/);
assert.doesNotMatch(d, /agoraMs - ultimoSnapshotBorracha > 900/);
assert.match(b, /export function apagarDoTracoCaminho/);
assert.match(b, /interpolacao fina[\s\S]{0,80}janela/);
assert.match(sw, /bancoiq-app-v100/);

// logica real: traco longo horizontal 1200 pontos (x 0..100%, y=100),
// largura 360px. Borracha cruza o meio: corte exato, 2 trechos,
// vizinhos intactos; longe = null sem tocar.
const traco = Array.from({ length: 1200 }, (_, i) =>
  [Math.round((i / 1199) * 10000) / 100, 100]);
const caminhoMeio = Array.from({ length: 25 }, (_, i) =>
  ({ x: 50, y: 52 + i * 4 })); // caminho vertical cruzando o traco
let trechos = apagarDoTracoCaminho(traco, caminhoMeio, 12, 360);
assert.equal(trechos.length, 2, "corte no meio = 2 trechos");
const fimEsq = trechos[0][trechos[0].length - 1][0];
const iniDir = trechos[1][0][0];
// raio 12px em 360 = 3,33% -> buraco ~43,3%..56,7% nao: centro 50%
// largura do buraco ~6,7% e simetrico
assert.ok(fimEsq > 45 && fimEsq < 48, `borda esquerda ${fimEsq}`);
assert.ok(iniDir > 52 && iniDir < 55, `borda direita ${iniDir}`);
assert.equal(apagarDoTracoCaminho(traco, [{ x: 50, y: 400 }], 12, 360), null,
  "longe nao encosta");
// caminho ao longo do traco apaga onde passar, sobra so as pontas
const caminhoLongo = Array.from({ length: 60 }, (_, i) =>
  ({ x: 20 + i, y: 100 }));
trechos = apagarDoTracoCaminho(traco, caminhoLongo, 12, 360);
assert.equal(trechos.length, 2);
assert.ok(trechos[0][trechos[0].length - 1][0] < 20);
assert.ok(trechos[1][0][0] > 79);
// equivalencia com o corte ponto a ponto (ciclo 42/44) num toque
const toque = apagarDoTracoCaminho(traco, [{ x: 50, y: 100 }], 12, 360);
const toqueAntigo = apagarDoTraco(traco, { x: 50, y: 100 }, 12, 360);
assert.equal(toque.length, toqueAntigo.length);
assert.ok(Math.abs(toque[0][toque[0].length - 1][0]
  - toqueAntigo[0][toqueAntigo[0].length - 1][0]) < 1.5, "mesmo corte do toque");

// gesto longo simulado: 120 flushes (2s a 60fps) arrastando a
// borracha sobre o traco de 1200 pontos + 30 tracos vizinhos
// longe; custo total tem que ficar folgado (< 8ms/flush medio,
// orcamento de frame 16ms com render junto)
const vizinhos = Array.from({ length: 30 }, (_, v) =>
  Array.from({ length: 300 }, (_, i) => [(i / 299) * 100, 300 + v * 40]));
let atual = [traco];
const t0 = performance.now();
for (let f = 0; f < 120; f++) {
  const cx = 5 + f * 0.75;
  const caminho = Array.from({ length: 12 }, (_, i) =>
    ({ x: cx + i * 0.06, y: 100 }));
  const proxima = [];
  for (const t of atual) {
    const r = apagarDoTracoCaminho(t, caminho, 12, 360);
    if (r === null) proxima.push(t); else proxima.push(...r);
  }
  for (const v of vizinhos) apagarDoTracoCaminho(v, caminho, 12, 360);
  atual = proxima;
}
const ms = performance.now() - t0;
console.log(`gesto longo 120 flushes: ${ms.toFixed(1)}ms total, ${(ms / 120).toFixed(2)}ms/flush`);
assert.ok(ms / 120 < 8, `flush medio ${(ms / 120).toFixed(2)}ms estourou`);
console.log("ciclo45 borracha leve ok");
