import assert from "node:assert";
import { readFileSync } from "node:fs";
import { apagarDoTraco } from "../app/lib/bussola.ts";

// Jon 2026-12-24 14:04: "A borracha ta limpando tudo pow, tem que
// limpar a onde eu tocar cara". Um traco longo (um arrasto) nao pode
// sumir inteiro ao encostar num ponto: apaga so o trecho tocado,
// o resto fica; traco nao tocado fica intacto.
const W = 360; // largura do celular em px; x dos pontos em %
const linha = (y) => Array.from({ length: 41 }, (_, i) => [i * 2.5, y]);
const tracoA = linha(100); // atravessa a tela
const tracoB = linha(200);

// tocar no meio do A (x=50% -> 180px, y=100), raio 14px
const restosA = apagarDoTraco(tracoA, { x: 50, y: 100 }, 14, W);
assert.ok(restosA.length >= 2, "resto do traco A deve ficar em trechos");
const pontosRestantes = restosA.flat();
assert.ok(!pontosRestantes.some(([x]) => x === 50), "algo foi apagado"); // interpolacao fina muda a contagem
assert.ok(pontosRestantes.length > 10, "nao apagou tudo");
assert.ok(pontosRestantes.every(([x, y]) =>
  Math.hypot((x / 100) * W - 180, y - 100) > 14), "so o trecho tocado sai");
assert.ok(pontosRestantes.some(([x]) => x < 20), "comeco do traco fica");
assert.ok(pontosRestantes.some(([x]) => x > 80), "fim do traco fica");

// tocar longe do B: B intacto (null = nada apagado)
assert.equal(apagarDoTraco(tracoB, { x: 50, y: 100 }, 14, W), null);

// apagar o traco inteiro so arrastando por cima dele todo:
// tocar em cada ponto nao deixa resto
let atual = [tracoA];
for (const [x, y] of tracoA) {
  const proximos = [];
  for (const t of atual) {
    const r = apagarDoTraco(t, { x, y }, 14, W);
    if (r === null) proximos.push(t); else proximos.push(...r);
  }
  atual = proximos;
}
assert.equal(atual.flat().length, 0, "arrastar por tudo apaga tudo");

// fiacao na tela: apagarNoPonto usa apagarDoTraco e nao remove o
// item inteiro sem antes tentar manter o resto
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
assert.match(d, /apagarDoTraco/);
assert.doesNotMatch(d, /tracoAtingido\(ajustados, p, 16, largura\)\) ids\.push/);
console.log("S-164 OK");
